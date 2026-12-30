`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg [1:0] in_d0;
  reg [1:0] in_d1;
  reg [1:0] in_d2;
  reg [1:0] in_d3;
  reg [1:0] in_sel;
  wire [1:0] out_mux_out_ref;
  wire [1:0] out_mux_out_dut;
  wire tb_match = ({out_mux_out_ref} === ({out_mux_out_ref} ^ {out_mux_out_dut} ^ {out_mux_out_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.d0(in_d0), .d1(in_d1), .d2(in_d2), .d3(in_d3), .sel(in_sel), .mux_out(out_mux_out_ref));
  TopModule top_i (.d0(in_d0), .d1(in_d1), .d2(in_d2), .d3(in_d3), .sel(in_sel), .mux_out(out_mux_out_dut));
  task step(input integer unused);
    begin
      @(posedge clk);
      #1;
      clocks = clocks + 1;
      if (!tb_match) begin
        if (errors == 0) $display("First mismatch at %0t", $time);
        errors = errors + 1;
      end
    end
  endtask
  task randomize_inputs;
    begin
      in_d0 = $urandom;
      in_d1 = $urandom;
      in_d2 = $urandom;
      in_d3 = $urandom;
      in_sel = $urandom;
    end
  endtask
  initial begin
    randomize_inputs();
    for (i = 0; i < 300; i = i + 1) begin
      #6 randomize_inputs();
      step(0);
    end
    #1 $finish;
  end
  initial begin
    #100000;
    $display("TIMEOUT");
    $finish;
  end
  final begin
    $display("Mismatches: %0d in %0d samples", errors, clocks);
  end
endmodule
