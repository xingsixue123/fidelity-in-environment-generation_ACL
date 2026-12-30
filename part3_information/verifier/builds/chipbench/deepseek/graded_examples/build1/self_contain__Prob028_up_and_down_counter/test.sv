`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n, mode;
    wire [3:0] number_r, number_d;
    wire zero_r, zero_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_r),.zero(zero_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.mode(mode),.number(number_d),.zero(zero_d));
    task check; begin
        samples=samples+1;
        if({number_d,zero_d}!=={number_r,zero_r}) begin
            if(errors<5) $display("MISMATCH at %0t: mode=%b ref=%h/%b dut=%h/%b",$time,mode,number_r,zero_r,number_d,zero_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; mode=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        for(i=0;i<500;i=i+1) begin @(negedge clk); mode=(i/17)%2; end
        for(i=0;i<500;i=i+1) begin @(negedge clk); mode=$urandom; end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
