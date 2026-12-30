`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst,we_i,is_in_delayslot_i; reg [4:0] waddr_i,raddr_i;
    reg [31:0] data_i,excepttype_i,current_inst_addr_i; reg [5:0] int_i;
    wire [31:0] data_r,data_d,count_r,count_d,compare_r,compare_d,status_r,status_d,cause_r,cause_d,epc_r,epc_d,config_r,config_d,prid_r,prid_d;
    wire timer_r,timer_d;
    wire [255:0] all_r={data_r,count_r,compare_r,status_r,cause_r,epc_r,config_r,prid_r,timer_r};
    wire [255:0] all_d={data_d,count_d,compare_d,status_d,cause_d,epc_d,config_d,prid_d,timer_d};
    RefModule r(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),
        .excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_r),.count_o(count_r),.compare_o(compare_r),.status_o(status_r),.cause_o(cause_r),.epc_o(epc_r),.config_o(config_r),.prid_o(prid_r),.timer_int_o(timer_r));
    TopModule d(.clk(clk),.rst(rst),.we_i(we_i),.waddr_i(waddr_i),.raddr_i(raddr_i),.data_i(data_i),
        .excepttype_i(excepttype_i),.int_i(int_i),.current_inst_addr_i(current_inst_addr_i),.is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_d),.count_o(count_d),.compare_o(compare_d),.status_o(status_d),.cause_o(cause_d),.epc_o(epc_d),.config_o(config_d),.prid_o(prid_d),.timer_int_o(timer_d));
    integer errors=0,samples=0,i,k;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=30) $display("MISMATCH t=%0t rst=%b we=%b wa=%0d ra=%0d di=%h exc=%h int=%h ref=%h dut=%h",$time,rst,we_i,waddr_i,raddr_i,data_i,excepttype_i,int_i,all_r,all_d); end end endtask
    always @(posedge clk) begin #1; check; end
    task wr(input [4:0] a, input [31:0] v); begin
        @(negedge clk); we_i=1; waddr_i=a; data_i=v;
        @(negedge clk); we_i=0; waddr_i=0; data_i=0;
    end endtask
    task rd(input [4:0] a); begin
        @(negedge clk); raddr_i=a;
        repeat(2) @(negedge clk);
    end endtask
    initial begin
        rst=1;we_i=0;waddr_i=0;raddr_i=0;data_i=0;excepttype_i=0;int_i=0;current_inst_addr_i=0;is_in_delayslot_i=0;
        repeat(3) @(negedge clk);
        @(negedge clk); rst=0;
        repeat(2) @(negedge clk);
        rd(5'd9); rd(5'd11); rd(5'd12); rd(5'd13); rd(5'd14); rd(5'd15); rd(5'd16); rd(5'd0);
        wr(5'd9,32'd100); rd(5'd9);
        wr(5'd11,32'd110); rd(5'd11);
        // wait for count to reach compare
        repeat(30) @(negedge clk);
        wr(5'd12,32'h00000002); rd(5'd12);
        wr(5'd14,32'hdeadbeef); rd(5'd14);
        wr(5'd13,32'h0000FC00); rd(5'd13);
        // int_i update of cause IP field
        @(negedge clk); int_i=6'h2A; repeat(3) @(negedge clk); rd(5'd13);
        @(negedge clk); int_i=6'h00;
        // exceptions
        @(negedge clk); excepttype_i=32'h8; current_inst_addr_i=32'h00001234; is_in_delayslot_i=0;
        @(negedge clk); excepttype_i=32'h0;
        rd(5'd14); rd(5'd13); rd(5'd12);
        // ERET clears EXL
        @(negedge clk); excepttype_i=32'hE;
        @(negedge clk); excepttype_i=32'h0;
        rd(5'd12);
        // delay slot exception
        @(negedge clk); excepttype_i=32'hA; current_inst_addr_i=32'h00002000; is_in_delayslot_i=1;
        @(negedge clk); excepttype_i=32'h0; is_in_delayslot_i=0;
        rd(5'd14); rd(5'd13);
        // exception while EXL already set: epc/BD must not change
        @(negedge clk); excepttype_i=32'h8; current_inst_addr_i=32'h00003000; is_in_delayslot_i=0;
        @(negedge clk); excepttype_i=32'h0;
        rd(5'd14); rd(5'd13);
        // interrupt always updates epc/bd
        @(negedge clk); excepttype_i=32'h1; current_inst_addr_i=32'h00004000; is_in_delayslot_i=0;
        @(negedge clk); excepttype_i=32'h0;
        rd(5'd14); rd(5'd13);
        // random writes/reads without exceptions
        for(k=0;k<300;k=k+1) begin
            @(negedge clk);
            we_i=($urandom%4==0); waddr_i=$urandom%32; data_i=$urandom;
            raddr_i=$urandom%20; int_i=$urandom; excepttype_i=0;
            if(k%50==0) begin rst=($urandom%8==0); end else rst=0;
        end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
