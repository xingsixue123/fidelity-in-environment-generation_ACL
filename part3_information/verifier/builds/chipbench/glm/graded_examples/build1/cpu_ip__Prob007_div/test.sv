`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst;
  reg in_signed_div_i;
  reg [31:0] in_opdata1_i;
  reg [31:0] in_opdata2_i;
  reg in_start_i;
  reg in_annul_i;
  wire [63:0] out_result_o_ref;
  wire [63:0] out_result_o_dut;
  wire out_ready_o_ref;
  wire out_ready_o_dut;
  wire tb_match = ({out_result_o_ref, out_ready_o_ref} === ({out_result_o_ref, out_ready_o_ref} ^ {out_result_o_dut, out_ready_o_dut} ^ {out_result_o_ref, out_ready_o_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst(rst), .signed_div_i(in_signed_div_i), .opdata1_i(in_opdata1_i), .opdata2_i(in_opdata2_i), .start_i(in_start_i), .annul_i(in_annul_i), .result_o(out_result_o_ref), .ready_o(out_ready_o_ref));
  TopModule top_i (.clk(clk), .rst(rst), .signed_div_i(in_signed_div_i), .opdata1_i(in_opdata1_i), .opdata2_i(in_opdata2_i), .start_i(in_start_i), .annul_i(in_annul_i), .result_o(out_result_o_dut), .ready_o(out_ready_o_dut));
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
      in_signed_div_i = $urandom;
      in_opdata1_i = $urandom;
      in_opdata2_i = $urandom;
      in_start_i = $urandom;
      in_annul_i = $urandom;
    end
  endtask
  initial begin
    rst = 1;
    randomize_inputs();
    repeat (3) step(0);
    rst = 0;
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
