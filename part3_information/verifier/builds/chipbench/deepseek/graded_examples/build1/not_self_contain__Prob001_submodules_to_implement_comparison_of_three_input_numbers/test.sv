`timescale 1ns/1ps
module slave_mod(
    input clk,
    input rst_n,
    input [7:0] a,
    input [7:0] b,
    output reg [7:0] c_out
);
    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) c_out <= 8'd0;
        else c_out <= (a < b) ? a : b;
    end
endmodule

module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n;
    reg [7:0] a,b,c;
    wire [7:0] d_r, d_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.a(a),.b(b),.c(c),.d(d_d));
    task check; begin
        samples=samples+1;
        if(d_d!==d_r) begin
            if(errors<5) $display("MISMATCH at %0t: a=%h b=%h c=%h ref=%h dut=%h",$time,a,b,c,d_r,d_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; a=0; b=0; c=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<3000;i=i+1) begin @(negedge clk); a=$urandom; b=$urandom; c=$urandom; end
        @(negedge clk); rst_n=0; #1; check;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
