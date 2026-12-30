`timescale 1ns/1ps
module tb;
  reg clk = 0;
  initial begin forever #5 clk = ~clk; end

  reg rst;
  reg we_i;
  reg [4:0] waddr_i;
  reg [4:0] raddr_i;
  reg [31:0] data_i;
  reg [31:0] excepttype_i;
  reg [5:0] int_i;
  reg [31:0] current_inst_addr_i;
  reg is_in_delayslot_i;
  wire [31:0] data_o_ref, data_o_dut;
  wire [31:0] count_o_ref, count_o_dut;
  wire [31:0] compare_o_ref, compare_o_dut;
  wire [31:0] status_o_ref, status_o_dut;
  wire [31:0] cause_o_ref, cause_o_dut;
  wire [31:0] epc_o_ref, epc_o_dut;
  wire [31:0] config_o_ref, config_o_dut;
  wire [31:0] prid_o_ref, prid_o_dut;
  wire timer_int_o_ref, timer_int_o_dut;

  integer errors = 0;
  integer samples = 0;
  reg check_en = 0;

  task check;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref} !== {data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut}) begin
          errors = errors + 1;
          if (errors <= 10) $display("MISMATCH t=%0t ref=%h dut=%h", $time, {data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref}, {data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut});
        end
      end
    end
  endtask

  RefModule ref_module (
      .clk(clk),
      .rst(rst),
      .we_i(we_i),
      .waddr_i(waddr_i),
      .raddr_i(raddr_i),
      .data_i(data_i),
      .excepttype_i(excepttype_i),
      .int_i(int_i),
      .current_inst_addr_i(current_inst_addr_i),
      .is_in_delayslot_i(is_in_delayslot_i),
      .data_o(data_o_ref),
      .count_o(count_o_ref),
      .compare_o(compare_o_ref),
      .status_o(status_o_ref),
      .cause_o(cause_o_ref),
      .epc_o(epc_o_ref),
      .config_o(config_o_ref),
      .prid_o(prid_o_ref),
      .timer_int_o(timer_int_o_ref)
  );
  TopModule dut (
      .clk(clk),
      .rst(rst),
      .we_i(we_i),
      .waddr_i(waddr_i),
      .raddr_i(raddr_i),
      .data_i(data_i),
      .excepttype_i(excepttype_i),
      .int_i(int_i),
      .current_inst_addr_i(current_inst_addr_i),
      .is_in_delayslot_i(is_in_delayslot_i),
      .data_o(data_o_dut),
      .count_o(count_o_dut),
      .compare_o(compare_o_dut),
      .status_o(status_o_dut),
      .cause_o(cause_o_dut),
      .epc_o(epc_o_dut),
      .config_o(config_o_dut),
      .prid_o(prid_o_dut),
      .timer_int_o(timer_int_o_dut)
  );

  always @(posedge clk or negedge clk) begin
    #1; check;
  end

  initial begin
    rst = 0;
    we_i = 0;
    waddr_i = 0;
    raddr_i = 0;
    data_i = 0;
    excepttype_i = 0;
    int_i = 0;
    current_inst_addr_i = 0;
    is_in_delayslot_i = 0;
    rst = 1;
    #1; check_en = 1;
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst = 0;
    begin : stim_blk
      integer i;
      // directed writes and reads
      @(negedge clk);
      we_i <= 1; waddr_i <= 5'd11; data_i <= 32'd25; raddr_i <= 5'd11;
      @(negedge clk);
      we_i <= 1; waddr_i <= 5'd9; data_i <= 32'd20; raddr_i <= 5'd9;
      @(negedge clk);
      we_i <= 0; raddr_i <= 5'd11;
      repeat (10) @(negedge clk);
      @(negedge clk);
      we_i <= 1; waddr_i <= 5'd12; data_i <= 32'h00000001; raddr_i <= 5'd12;
      @(negedge clk);
      we_i <= 1; waddr_i <= 5'd14; data_i <= 32'h00000044; raddr_i <= 5'd14;
      @(negedge clk);
      we_i <= 0; raddr_i <= 5'd15;
      @(negedge clk);
      raddr_i <= 5'd16;
      @(negedge clk);
      raddr_i <= 5'd13;
      @(negedge clk);
      // directed exceptions
      excepttype_i <= 32'h00000008; is_in_delayslot_i <= 1; current_inst_addr_i <= 32'h100;
      @(negedge clk);
      excepttype_i <= 32'h0000000a; is_in_delayslot_i <= 0; current_inst_addr_i <= 32'h200;
      @(negedge clk);
      excepttype_i <= 32'h0000000e;
      @(negedge clk);
      excepttype_i <= 0;
      repeat (10) @(negedge clk);
      // random activity
      for (i = 0; i < 2000; i = i + 1) begin
        @(negedge clk);
        rst <= (($urandom % 100) == 0);
        we_i <= (($urandom % 10) < 4);
        waddr_i <= $urandom;
        raddr_i <= $urandom;
        data_i <= $urandom;
        excepttype_i <= (($urandom % 8) == 0) ? $urandom : 0;
        int_i <= $urandom;
        current_inst_addr_i <= $urandom;
        is_in_delayslot_i <= $urandom;
      end
      repeat (20) @(negedge clk);
    end
    $finish;
  end

  initial begin
    #1000000;
    $display("TIMEOUT");
    $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
