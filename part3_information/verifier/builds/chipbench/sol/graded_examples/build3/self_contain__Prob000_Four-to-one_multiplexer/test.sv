`timescale 1ns/1ps
module tb;
  integer errors=0, samples=0;
  reg [1:0] d0;
  reg [1:0] d1;
  reg [1:0] d2;
  reg [1:0] d3;
  reg [1:0] sel;
  wire [1:0] ref_mux_out, dut_mux_out;
  RefModule ref_inst (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(ref_mux_out));
  TopModule dut_inst (.d0(d0), .d1(d1), .d2(d2), .d3(d3), .sel(sel), .mux_out(dut_mux_out));
  task check;
    begin
      samples=samples+1;
      if ({ref_mux_out} !== {dut_mux_out}) begin
        errors=errors+1;
        if (errors<8) $display("Mismatch at %0t sample %0d",$time,samples);
      end
    end
  endtask
  initial d0=0;
  initial d1=0;
  initial d2=0;
  initial d3=0;
  initial sel=0;
  initial begin
    #2;
    repeat (800) begin
      #5;
      d0=$urandom;
      d1=$urandom;
      d2=$urandom;
      d3=$urandom;
      sel=$urandom;
      #1; check;
    end
    $finish;
  end
  initial begin #100000; $display("TIMEOUT"); $finish; end
  final $display("Mismatches: %0d in %0d samples",errors,samples);
endmodule
