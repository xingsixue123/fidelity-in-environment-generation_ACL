`timescale 1ns/1ps
module tb;
  reg [1:0] d0 = 0;
  reg [1:0] d1 = 0;
  reg [1:0] d2 = 0;
  reg [1:0] d3 = 0;
  reg [1:0] sel = 0;
  wire [1:0] mux_out_ref, mux_out_dut;
  integer errors=0, samples=0;
  reg checking=0, done=0;
  integer i,j,k,n;
  reg [31:0] seed=32'h454021d7;
  function [31:0] rng;
    input dummy;
    begin seed=seed^(seed<<13); seed=seed^(seed>>17); seed=seed^(seed<<5); rng=seed; end
  endfunction
  RefModule oracle (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_ref));
  TopModule dut (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(mux_out_dut));
  task check;
    reg bad;
    begin
      if(checking) begin
        samples=samples+1; bad=0;
        if ((1) && (mux_out_dut !== mux_out_ref)) begin
          bad=1;
          if(errors<8) $display("mux_out at %0t: expected %h, got %h", $time, mux_out_ref, mux_out_dut);
        end
        if(bad) errors=errors+1;
      end
    end
  endtask
  task tick; begin #2; check(); end endtask

  initial begin
    checking=1;
    for(i=0;i<1024;i=i+1) begin {sel,d3,d2,d1,d0}=i; tick(); end
    done=1; $finish;
  end
  initial begin #10000000; $display("TIMEOUT"); $finish; end
  final begin
    if(!done) errors=errors+1;
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
