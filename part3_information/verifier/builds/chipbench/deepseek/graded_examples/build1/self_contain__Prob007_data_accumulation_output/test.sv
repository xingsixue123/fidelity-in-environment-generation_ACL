`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, valid_a, ready_b;
    reg [7:0] data_in;
    wire ready_a_r, valid_b_r, ready_a_d, valid_b_d;
    wire [9:0] data_out_r, data_out_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),
        .ready_a(ready_a_r),.valid_b(valid_b_r),.data_out(data_out_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.data_in(data_in),.valid_a(valid_a),.ready_b(ready_b),
        .ready_a(ready_a_d),.valid_b(valid_b_d),.data_out(data_out_d));
    task check; begin
        samples=samples+1;
        if({ready_a_d,valid_b_d,data_out_d} !== {ready_a_r,valid_b_r,data_out_r}) begin
            if(errors<5) $display("MISMATCH at %0t: data=%h va=%b rb=%b ref=%b/%b/%h dut=%b/%b/%h",
                $time,data_in,valid_a,ready_b,ready_a_r,valid_b_r,data_out_r,ready_a_d,valid_b_d,data_out_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; valid_a=0; ready_b=0; data_in=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<2000;i=i+1) begin
            @(negedge clk);
            valid_a=($urandom%5)!=0;
            ready_b=($urandom%4)!=0;
            data_in=$urandom;
        end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
