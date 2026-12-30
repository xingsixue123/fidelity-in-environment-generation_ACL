`timescale 1ns/1ps
module tb;
    reg clk=0; always #5 clk=~clk;
    reg rst_n;
    reg [1:0] wave_choice;
    wire [4:0] wave_r, wave_d;
    integer errors=0, samples=0, i;
    RefModule refmod(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_r));
    TopModule dut(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_d));
    task check; begin
        samples=samples+1;
        if(wave_d!==wave_r) begin
            if(errors<5) $display("MISMATCH at %0t: choice=%0d ref=%0d dut=%0d",$time,wave_choice,wave_r,wave_d);
            errors=errors+1;
        end
    end endtask
    always @(posedge clk) begin #1; check; end
    initial begin
        rst_n=0; wave_choice=0;
        repeat(2) @(negedge clk);
        @(negedge clk); rst_n=1;
        repeat(45) @(negedge clk);
        wave_choice=1; repeat(30) @(negedge clk);
        wave_choice=2; repeat(90) @(negedge clk);
        wave_choice=0; repeat(40) @(negedge clk);
        wave_choice=2; repeat(25) @(negedge clk);
        wave_choice=1; repeat(15) @(negedge clk);
        for(i=0;i<300;i=i+1) begin
            @(negedge clk);
            if(($urandom%7)==0) wave_choice=$urandom;
        end
        @(negedge clk); rst_n=0;
        repeat(3) @(negedge clk);
        $finish;
    end
    final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
