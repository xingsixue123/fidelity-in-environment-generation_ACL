`timescale 1ns/1ps
module tb;
  reg clk = 0;
  reg rst_n = 0;
  reg [1:0] wave_choice = 0;
  wire [4:0] wave_ref, wave_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h5c558274;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_ref));
  TopModule dut (.clk(clk), .rst_n(rst_n), .wave_choice(wave_choice), .wave(wave_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (wave_dut !== wave_ref)) begin
          bad=1;
          if(errors<8) $display("wave at %0t: expected %h, got %h", $time, wave_ref, wave_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick;
    begin
      #4; check(); clk=1; #1; check();
      #4; clk=0; #1; check();
    end
  endtask
  task reset_dut;
    begin
      rst_n=1; #1; rst_n=0; #1;
      checking=1; check();
      tick(); checking=1; tick();
      rst_n=1; #1; check();
    end
  endtask
  task short_reset;
    begin
      #1; rst_n=0; #1; check();
      #1; rst_n=1; #1; check();
    end
  endtask

  initial begin
    reset_dut();

    for(i=0;i<3;i=i+1)begin wave_choice=i;reset_dut();repeat(105)tick();end
    for(i=0;i<100;i=i+1)begin wave_choice=rng(0)%3;n=rng(0)%45+1;repeat(n)tick();end
    for(i=0;i<3;i=i+1)begin wave_choice=i;repeat(7)tick();reset_dut();repeat(30)tick();end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
