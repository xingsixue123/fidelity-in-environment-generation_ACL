`timescale 1ns/1ps
module tb;
  reg clk=0; always #5 clk=~clk;
  reg rst_n; reg [1:0] wave_choice; wire [4:0] wave_r,wave_d;
  integer errors=0,samples=0,k,j;
  RefModule r(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_r));
  TopModule d(.clk(clk),.rst_n(rst_n),.wave_choice(wave_choice),.wave(wave_d));
  task check; begin #1; samples=samples+1;
    if(wave_r!==wave_d) begin errors=errors+1; if(errors<8) $display("Mismatch time=%0t choice=%d ref=%d dut=%d",$time,wave_choice,wave_r,wave_d); end
  end endtask
  always @(posedge clk) check;
  initial begin
    rst_n=0; wave_choice=0;
    check;
    repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1; wave_choice=0;
    repeat(120) @(negedge clk);
    for(j=0;j<4;j=j+1) begin
      @(negedge clk); wave_choice=j[1:0];
      repeat(90) @(negedge clk);
    end
    for(k=0;k<500;k=k+1) begin
      @(negedge clk); wave_choice=$urandom;
    end
    @(negedge clk); rst_n=0; repeat(3) @(negedge clk);
    @(negedge clk); rst_n=1; wave_choice=2'd2; repeat(80) @(negedge clk);
    $finish;
  end
  initial begin #2000000 $display("TIMEOUT"); $finish; end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
