`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, set;
    reg [3:0] set_num;
    wire zero_r, zero_d;
    wire [3:0] number_r, number_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_r),.number(number_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.set(set),.set_num(set_num),.zero(zero_d),.number(number_d));
    task check; begin
        samples=samples+1;
        if({zero_d,number_d}!=={zero_r,number_r}) begin
            if(errors<5) $display("MISMATCH at %0t: set=%b sn=%h ref=%b/%h dut=%b/%h",$time,set,set_num,zero_r,number_r,zero_d,number_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; set=0; set_num=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<1200;i=i+1) begin @(negedge clk); set=($urandom%4)==0; set_num=$urandom; end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
