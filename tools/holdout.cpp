// In-process timer. Link three separately compiled scorers and the local
// queue control. CGTea's graph construction and all input checks are untimed.
#include <chrono>
#include <cstdint>
#include <ctime>
#include <iostream>
#include <string>
#include <vector>
#include "reports/MostarIndex.cpp"

using Bytes = const unsigned char*;
#define ENTRY(name) extern "C" std::int64_t name(unsigned, std::size_t, Bytes)
ENTRY(mostar_score);
ENTRY(prior_score);
ENTRY(control);
ENTRY(disabled_score);
extern "C" std::int64_t mostar_score_route(unsigned, std::size_t, Bytes, unsigned*);

int main() {
    using Clock = std::chrono::steady_clock;
    unsigned n, m, diameter, index, ablate;
    std::int64_t score;
    while (std::cin >> n >> m >> diameter >> score >> index >> ablate) {
        if (std::cin.get() != '\n' || n<2 || n>10000 || m>n*(n-1)/2) return 1;
        std::vector<unsigned char> data(4*m);
        if (!std::cin.read(reinterpret_cast<char*>(data.data()), data.size())) return 2;
        Graph g(n);
        auto weights = boost::get(boost::edge_weight, g);
        std::vector<unsigned char> pairs(n*n);
        for (unsigned i=0;i<4*m;i+=4) {
            unsigned u=data[i]+256u*data[i+1], v=data[i+2]+256u*data[i+3];
            if (u>=v || v>=n || pairs[u*n+v]++) return 3;
            auto [edge, inserted]=boost::add_edge(u,v,g);
            if (!inserted) return 4;
            boost::put(weights,edge,1);
        }
        bool equal = true;
        for_each_e_const(g,[&](Edge e) {
            unsigned u=boost::source(e,g), v=boost::target(e,g);
            if(u>v) std::swap(u,v);
            if (pairs[u*n+v] != 1) equal = false;
            pairs[u*n+v]=0;
        });
        for (auto x:pairs) if (x) equal=false;
        if (!equal || boost::num_edges(g)!=m) return 5;
        const auto expected=(score<<16)|diameter;
        unsigned route=0;
        if (mostar_score_route(n,data.size(),data.data(),&route)!=expected ||
            (ablate && route!=2)) return 6;
        MostarIndex report;
        const std::string decimal=std::to_string(score);
        auto call = [&](unsigned k) {
            switch (k) {
            case 0:return mostar_score(n,data.size(),data.data())==expected;
            case 1:return prior_score(n,data.size(),data.data())==expected;
            case 2:return control(n,data.size(),data.data())==expected;
            case 3:return report.report(g)==decimal;
            default:return disabled_score(n,data.size(),data.data())==expected;
            }
        };
        unsigned count=4+ablate;
        std::cout<<route<<" "<<CLOCKS_PER_SEC;
        for(unsigned r=0;r<=8;++r) for(unsigned j=0;j<count;++j) {
            // Main four rotate evenly. The optional disabled run follows each round.
            unsigned k=j==4 ? 4 : (index+j+r)%4;
            auto cpu=std::clock();
            auto start=Clock::now();
            bool valid=call(k);
            auto stop=Clock::now();
            auto ticks=std::clock()-cpu;
            auto ns=std::chrono::duration_cast<std::chrono::nanoseconds>(stop-start).count();
            if (!valid || ns<=0 || ticks<0) return 7;
            if(r) std::cout<<" "<<k<<" "<<ns<<" "<<ticks;
        }
        std::cout<<std::endl;
    }
    return std::cin.eof()?0:8;
}
