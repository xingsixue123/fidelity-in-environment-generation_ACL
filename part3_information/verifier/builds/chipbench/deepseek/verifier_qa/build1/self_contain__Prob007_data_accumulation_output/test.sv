`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, valid_a, ready_b; reg [7:0] din; wire ready_r,valid_r,ready_d,valid_d; wire [9:0] do_r,do_d;
    integer errors=0,samples=0,i;
    RefModule r(.clk(clk),.rst_n(rst_n),.data_in(din),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_r),.valid_b(valid_r),.data_out(do_r));
    TopModule d(.clk(clk),.rst_n(rst_n),.data_in(din),.valid_a(valid_a),.ready_b(ready_b),.ready_a(ready_d),.valid_b(valid_d),.data_out(do_d));
    task chk; begin
        samples=samples+1;
        if({ready_r,valid_r,do_r} !== ({ready_r,valid_r,do_r} ^ {ready_d,valid_d,do_d} ^ {ready_r,valid_r,do_r})) begin
            if(errors==0) $display("First mismatch at %0t ref=%b/%b/%h dut=%b/%b/%h",$time,ready_r,valid_r,do_r,ready_d,valid_d,do_d); errors=errors+1;
        end
    end endtask
    initial begin
        rst_n=0; valid_a=0; ready_b=0; din=0;
        repeat(3) @(negedge clk);
        rst_n=1;
        // full-speed burst
        for(i=0;i<40;i=i+1) begin
            @(negedge clk); valid_a=1; ready_b=1; din=$urandom;
            @(posedge clk); #1; chk;
        end
        // backpressure and random traffic
        for(i=0;i<250;i=i+1) begin
            @(negedge clk); valid_a=($urandom%5)!=0; ready_b=($urandom%3)!=0; din=$urandom;
            @(posedge clk); #1; chk;
        end
        @(negedge clk); rst_n=0; #1; chk;
        @(posedge clk); #1; chk;
        @(negedge clk); rst_n=1;
        for(i=0;i<60;i=i+1) begin
            @(negedge clk); valid_a=1; ready_b=($urandom%4)!=0; din=$urandom;
            @(posedge clk); #1; chk;
        end
        $finish;
    end
    initial begin #300000; $display("TIMEOUT"); $finish; end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
