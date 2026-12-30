`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, valid_in;
    reg [7:0] data_in;
    wire valid_out_r, valid_out_d;
    wire [15:0] data_out_r, data_out_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_r),.data_out(data_out_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.valid_in(valid_in),.data_in(data_in),.valid_out(valid_out_d),.data_out(data_out_d));
    task check; begin
        samples=samples+1;
        if({valid_out_d,data_out_d} !== {valid_out_r,data_out_r}) begin
            if(errors<5) $display("MISMATCH at %0t: v=%b d=%h ref=%b/%h dut=%b/%h",$time,valid_in,data_in,valid_out_r,data_out_r,valid_out_d,data_out_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    always @(negedge clk) begin #1; check; end
    initial begin
        rst_n=0; valid_in=0; data_in=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<2000;i=i+1) begin @(negedge clk); valid_in=($urandom%4)!=0; data_in=$urandom; end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
