`timescale 1ns/1ps
module tb;
  reg [1:0] d0;
  reg [1:0] d1;
  reg [1:0] d2;
  reg [1:0] d3;
  reg [1:0] sel;
  wire [1:0] ref_mux_out, dut_mux_out;
  RefModule ref_u (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(ref_mux_out));
  TopModule dut_u (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(dut_mux_out));
  integer errors=0, samples=0;
  task check;
    begin
      samples=samples+1;
      if ((ref_mux_out !== dut_mux_out)) begin
        errors=errors+1;
        if (errors < 8) $display("Mismatch at %0t", $time);
      end
    end
  endtask
  reg completed=0;
  final $display("Mismatches: %0d in %0d samples", errors+(completed?0:1), samples);
  initial begin #2000000; $display("TIMEOUT"); $finish; end
  initial d0=0;
  initial d1=0;
  initial d2=0;
  initial d3=0;
  initial sel=0;
  always @(*) begin #1; if (testing) check; end
  reg testing=0;
  integer i;
  initial begin
    #2;
    testing=1;
    for (i=0;i<4;i=i+1) begin d0=i; #2; check; end
    for (i=0;i<4;i=i+1) begin d1=i; #2; check; end
    for (i=0;i<4;i=i+1) begin d2=i; #2; check; end
    for (i=0;i<4;i=i+1) begin d3=i; #2; check; end
    for (i=0;i<4;i=i+1) begin sel=i; #2; check; end
    for (i=0;i<500;i=i+1) begin
      d0=$urandom;
      d1=$urandom;
      d2=$urandom;
      d3=$urandom;
      sel=$urandom;
      #2; check;
    end
    completed=1;
    $finish;
  end
endmodule
