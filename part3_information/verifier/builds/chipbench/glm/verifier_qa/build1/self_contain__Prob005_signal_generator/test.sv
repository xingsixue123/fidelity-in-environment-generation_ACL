`timescale 1ps/1ps
module tb;
  reg clk=0,rst_n; reg [1:0] wave_choice; logic [4:0] wave_ref,wave_dut; integer errors=0,samples=0,i;
  always #5 clk=~clk;
  RefModule u_ref(.clk,.rst_n,.wave_choice,.wave(wave_ref)); TopModule dut(.clk,.rst_n,.wave_choice,.wave(wave_dut));
  always @(posedge clk) begin #1; samples++; if(wave_dut!==wave_ref) errors++; end
  initial begin
    rst_n=0;wave_choice=0;#3;samples++;if(wave_dut!==wave_ref)errors++;@(negedge clk);rst_n=1;
    for(i=0;i<300;i++) begin
      @(negedge clk);
      if(i==70) wave_choice=1; if(i==120) wave_choice=2; if(i==180) wave_choice=0; if(i==240) wave_choice=1;
    end
    #2 $finish; end
  initial begin #100000 $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
