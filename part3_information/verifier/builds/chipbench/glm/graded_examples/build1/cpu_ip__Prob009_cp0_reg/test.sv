`timescale 1ns/1ns
module tb;
  reg clk = 0;
  integer clocks = 0;
  integer errors = 0;
  integer i;
  reg rst;
  reg in_we_i;
  reg [4:0] in_waddr_i;
  reg [4:0] in_raddr_i;
  reg [31:0] in_data_i;
  reg [31:0] in_excepttype_i;
  reg [5:0] in_int_i;
  reg [31:0] in_current_inst_addr_i;
  reg in_is_in_delayslot_i;
  wire [31:0] out_data_o_ref;
  wire [31:0] out_data_o_dut;
  wire [31:0] out_count_o_ref;
  wire [31:0] out_count_o_dut;
  wire [31:0] out_compare_o_ref;
  wire [31:0] out_compare_o_dut;
  wire [31:0] out_status_o_ref;
  wire [31:0] out_status_o_dut;
  wire [31:0] out_cause_o_ref;
  wire [31:0] out_cause_o_dut;
  wire [31:0] out_epc_o_ref;
  wire [31:0] out_epc_o_dut;
  wire [31:0] out_config_o_ref;
  wire [31:0] out_config_o_dut;
  wire [31:0] out_prid_o_ref;
  wire [31:0] out_prid_o_dut;
  wire out_timer_int_o_ref;
  wire out_timer_int_o_dut;
  wire tb_match = ({out_data_o_ref, out_count_o_ref, out_compare_o_ref, out_status_o_ref, out_cause_o_ref, out_epc_o_ref, out_config_o_ref, out_prid_o_ref, out_timer_int_o_ref} === ({out_data_o_ref, out_count_o_ref, out_compare_o_ref, out_status_o_ref, out_cause_o_ref, out_epc_o_ref, out_config_o_ref, out_prid_o_ref, out_timer_int_o_ref} ^ {out_data_o_dut, out_count_o_dut, out_compare_o_dut, out_status_o_dut, out_cause_o_dut, out_epc_o_dut, out_config_o_dut, out_prid_o_dut, out_timer_int_o_dut} ^ {out_data_o_ref, out_count_o_ref, out_compare_o_ref, out_status_o_ref, out_cause_o_ref, out_epc_o_ref, out_config_o_ref, out_prid_o_ref, out_timer_int_o_ref}));
  always #5 clk = ~clk;
  always @(negedge clk) begin
    clocks = clocks + 1;
    if (!tb_match) errors = errors + 1;
  end
  RefModule ref_i (.clk(clk), .rst(rst), .we_i(in_we_i), .waddr_i(in_waddr_i), .raddr_i(in_raddr_i), .data_i(in_data_i), .excepttype_i(in_excepttype_i), .int_i(in_int_i), .current_inst_addr_i(in_current_inst_addr_i), .is_in_delayslot_i(in_is_in_delayslot_i), .data_o(out_data_o_ref), .count_o(out_count_o_ref), .compare_o(out_compare_o_ref), .status_o(out_status_o_ref), .cause_o(out_cause_o_ref), .epc_o(out_epc_o_ref), .config_o(out_config_o_ref), .prid_o(out_prid_o_ref), .timer_int_o(out_timer_int_o_ref));
  TopModule top_i (.clk(clk), .rst(rst), .we_i(in_we_i), .waddr_i(in_waddr_i), .raddr_i(in_raddr_i), .data_i(in_data_i), .excepttype_i(in_excepttype_i), .int_i(in_int_i), .current_inst_addr_i(in_current_inst_addr_i), .is_in_delayslot_i(in_is_in_delayslot_i), .data_o(out_data_o_dut), .count_o(out_count_o_dut), .compare_o(out_compare_o_dut), .status_o(out_status_o_dut), .cause_o(out_cause_o_dut), .epc_o(out_epc_o_dut), .config_o(out_config_o_dut), .prid_o(out_prid_o_dut), .timer_int_o(out_timer_int_o_dut));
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
      in_we_i = $urandom;
      in_waddr_i = $urandom;
      in_raddr_i = $urandom;
      in_data_i = $urandom;
      in_excepttype_i = $urandom;
      in_int_i = $urandom;
      in_current_inst_addr_i = $urandom;
      in_is_in_delayslot_i = $urandom;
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
