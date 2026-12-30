`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg  clk;
  reg  rst_n;
  reg [1:0] wave_choice;
  wire [4:0] ref_wave, dut_wave;
  RefModule ref_inst (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(ref_wave));
  TopModule dut_inst (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(dut_wave));
  initial begin clk=0; forever #5 clk=~clk; end
  task check;
    begin
      samples=samples+1;
      if ({ref_wave} !== {dut_wave}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial rst_n=0;
  initial wave_choice=0;
  initial begin
    #2;
    repeat (3) @(negedge clk);
    #1; check;
    rst_n=1;
    #1; check;
    wave_choice=0;
    repeat (65) begin @(posedge clk); #2; check; end
    @(negedge clk); wave_choice=1;
    repeat (50) begin @(posedge clk); #2; check; end
    @(negedge clk); wave_choice=2;
    repeat (90) begin @(posedge clk); #2; check; end
    repeat (800) begin
      @(negedge clk);
      wave_choice=($urandom%3);
      #1; check;
      @(posedge clk); #2; check;
    end
    @(negedge clk); rst_n=0; #1; check;
    repeat (2) begin @(posedge clk); #2; check; end
    @(negedge clk); rst_n=1; #1; check;
    repeat (24) begin @(posedge clk); #2; check; end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
