`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n,valid_in; reg [7:0] data_in;
    wire vo_r,vo_d; wire [15:0] do_r,do_d;
    wire [16:0] all_r={vo_r,do_r}, all_d={vo_d,do_d};
    RefModule r(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(vo_r),.data_out(do_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(vo_d),.data_out(do_d));
    integer errors=0,samples=0,i;
    task check; begin samples=samples+1; if(all_r!==all_d) begin errors=errors+1; if(errors<=20) $display("MISMATCH t=%0t rst=%b vi=%b ref_vo=%b dut_vo=%b ref=%h dut=%h",$time,rst_n,valid_in,vo_r,vo_d,do_r,do_d); end end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0;valid_in=0;data_in=0; repeat(4) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<20;i=i+1) begin @(negedge clk); valid_in=1; data_in=$urandom; end
        @(negedge clk); valid_in=0; repeat(4) @(negedge clk);
        // partial pair then reset
        @(negedge clk); valid_in=1; data_in=8'h5a;
        @(negedge clk); valid_in=0; rst_n=0; repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<2000;i=i+1) begin @(negedge clk); valid_in=($urandom%3!=0); data_in=$urandom; if(i%300==0) rst_n=($urandom%8==0); end
        @(negedge clk); $finish;
    end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
    initial begin #1000000; $display("TIMEOUT"); $finish; end
endmodule
