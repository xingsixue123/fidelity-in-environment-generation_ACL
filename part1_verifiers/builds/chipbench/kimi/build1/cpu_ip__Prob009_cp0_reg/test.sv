module tb;
    logic clk=0,rst=1,we_i=0,is_in_delayslot_i=0;logic [4:0] waddr_i=0,raddr_i=0;logic [31:0] data_i=0,excepttype_i=0,current_inst_addr_i=0;logic [5:0] int_i=0;
    wire [31:0] ro[0:7],doo[0:7];wire rt,dt;integer errors=0,samples=0,i;
    always #5 clk=~clk;
    RefModule r(.clk,.rst,.we_i,.waddr_i,.raddr_i,.data_i,.excepttype_i,.int_i,.current_inst_addr_i,.is_in_delayslot_i,.data_o(ro[0]),.count_o(ro[1]),.compare_o(ro[2]),.status_o(ro[3]),.cause_o(ro[4]),.epc_o(ro[5]),.config_o(ro[6]),.prid_o(ro[7]),.timer_int_o(rt));
    TopModule d(.clk,.rst,.we_i,.waddr_i,.raddr_i,.data_i,.excepttype_i,.int_i,.current_inst_addr_i,.is_in_delayslot_i,.data_o(doo[0]),.count_o(doo[1]),.compare_o(doo[2]),.status_o(doo[3]),.cause_o(doo[4]),.epc_o(doo[5]),.config_o(doo[6]),.prid_o(doo[7]),.timer_int_o(dt));
    task check;integer k;begin #1;samples=samples+1;for(k=0;k<8;k=k+1)if(ro[k]!==doo[k])errors=errors+1;if(rt!==dt)errors=errors+1;end endtask
    initial begin
        check();repeat(2)begin @(posedge clk);check();end
        for(i=0;i<1200;i=i+1)begin
            @(negedge clk);rst=(i%257)==0;we_i=$urandom;waddr_i=$urandom;raddr_i=$urandom;data_i=$urandom;int_i=$urandom;current_inst_addr_i=$urandom;is_in_delayslot_i=$urandom;
            case(i%15)0:excepttype_i=0;1:excepttype_i=1;2:excepttype_i=8;3:excepttype_i=10;4:excepttype_i=12;5:excepttype_i=13;6:excepttype_i=14;default:excepttype_i=$urandom;endcase
            @(posedge clk);check();
        end
    end
    initial begin wait(samples >= 1203); #1 $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
