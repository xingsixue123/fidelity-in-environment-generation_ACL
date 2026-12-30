`timescale 1ns/1ps
module tb;logic clk=0;always #5 clk=~clk;logic rst_n;logic [1:0] wave_choice;wire [4:0] wave,rwave;integer errors=0,samples=0,i;
    RefModule refm(.*,.wave(rwave));TopModule dut(.*);
    initial begin rst_n=0;wave_choice=0;#2;@(negedge clk);rst_n=1;
        repeat(45)@(negedge clk);wave_choice=1;repeat(50)@(negedge clk);wave_choice=2;repeat(90)@(negedge clk);
        for(i=0;i<600;i=i+1)begin wave_choice=$urandom_range(0,3);@(negedge clk);end #1 rst_n=0;#2;@(negedge clk);$finish;end
    always @(posedge clk)begin #1;samples=samples+1;if(wave!==rwave)errors=errors+1;end
    always @(negedge rst_n)begin #1;samples=samples+1;if(wave!==rwave)errors=errors+1;end
    final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
