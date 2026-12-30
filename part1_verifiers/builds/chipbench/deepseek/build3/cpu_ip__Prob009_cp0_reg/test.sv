`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,we_i,is_in_delayslot_i; reg [4:0] waddr_i,raddr_i; reg [31:0] data_i,excepttype_i,current_inst_addr_i; reg [5:0] int_i;
    wire [31:0] do1,do2,co1,co2,cmp1,cmp2,st1,st2,ca1,ca2,ep1,ep2,cf1,cf2,pr1,pr2; wire ti1,ti2; integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(do1),.count_o(co1),.compare_o(cmp1),.status_o(st1),.cause_o(ca1),.epc_o(ep1),.config_o(cf1),.prid_o(pr1),.timer_int_o(ti1));
    TopModule d(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),.excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),.data_o(do2),.count_o(co2),.compare_o(cmp2),.status_o(st2),.cause_o(ca2),.epc_o(ep2),.config_o(cf2),.prid_o(pr2),.timer_int_o(ti2));
    always @(posedge clk) begin #1; samples=samples+1;
        if ({do1,co1,cmp1,st1,ca1,ep1,cf1,pr1,ti1}!=={do2,co2,cmp2,st2,ca2,ep2,cf2,pr2,ti2}) begin
            errors=errors+1;
            if(errors<8) $display("bad t=%0t rst=%b ex=%h ref d=%h c=%h cmp=%h st=%h ca=%h ep=%h cf=%h pr=%h ti=%b dut d=%h c=%h cmp=%h st=%h ca=%h ep=%h cf=%h pr=%h ti=%b",$time,rst,excepttype_i,do1,co1,cmp1,st1,ca1,ep1,cf1,pr1,ti1,do2,co2,cmp2,st2,ca2,ep2,cf2,pr2,ti2);
        end
    end
    task rd(input [4:0] a); begin @(negedge clk); raddr_i=a; end endtask
    task wr(input [4:0] a, input [31:0] v); begin @(negedge clk); we_i=1; waddr_i=a; data_i=v; @(negedge clk); we_i=0; end endtask
    task exc(input [31:0] e, input dl); begin @(negedge clk); excepttype_i=e; is_in_delayslot_i=dl; current_inst_addr_i=32'h1234; @(negedge clk); excepttype_i=0; end endtask
    initial begin
        rst=1; we_i=0; waddr_i=0; raddr_i=0; data_i=0; excepttype_i=0; int_i=0; current_inst_addr_i=0; is_in_delayslot_i=0;
        repeat(3) @(negedge clk); rd(15); rd(16); rd(12); rd(13); rd(14);
        @(negedge clk); rst=0;
        rd(9); rd(11); rd(12); rd(13); rd(14); rd(15); rd(16); rd(8);
        wr(9,32'h10); rd(9);
        wr(11,32'h18); rd(11);
        repeat(20) @(negedge clk); rd(9); rd(13);
        wr(11,32'h0); wr(12,32'h10000001); rd(12);
        wr(13,32'h00000300); rd(13);
        wr(14,32'habcdef01); rd(14);
        @(negedge clk); int_i=6'b101010; repeat(2) @(negedge clk);
        exc(32'h00000008,0); rd(12); rd(13); rd(14);
        exc(32'h0000000a,1); rd(12); rd(13); rd(14);
        exc(32'h0000000e,0); rd(12);
        exc(32'h00000001,1); rd(12); rd(13); rd(14);
        exc(32'h0000000d,0); rd(13);
        for(i=0;i<120;i=i+1) begin @(negedge clk); raddr_i=$urandom; we_i=$urandom; waddr_i=$urandom; data_i=$urandom; excepttype_i=($urandom%8==0)?$urandom:0; int_i=$urandom; current_inst_addr_i=$urandom; is_in_delayslot_i=$urandom; end
        @(negedge clk); rst=1; repeat(3) @(negedge clk); $finish;
    end
    initial begin #60000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
