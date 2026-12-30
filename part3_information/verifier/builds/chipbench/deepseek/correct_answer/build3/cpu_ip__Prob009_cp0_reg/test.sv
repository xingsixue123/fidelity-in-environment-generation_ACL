`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg rst;
  reg we_i;
  reg [4:0] waddr_i;
  reg [4:0] raddr_i;
  reg [31:0] data_i;
  reg [31:0] excepttype_i;
  reg [5:0] int_i;
  reg [31:0] current_inst_addr_i;
  reg is_in_delayslot_i;
  wire [31:0] data_o_ref;
  wire [31:0] data_o_dut;
  wire [31:0] count_o_ref;
  wire [31:0] count_o_dut;
  wire [31:0] compare_o_ref;
  wire [31:0] compare_o_dut;
  wire [31:0] status_o_ref;
  wire [31:0] status_o_dut;
  wire [31:0] cause_o_ref;
  wire [31:0] cause_o_dut;
  wire [31:0] epc_o_ref;
  wire [31:0] epc_o_dut;
  wire [31:0] config_o_ref;
  wire [31:0] config_o_dut;
  wire [31:0] prid_o_ref;
  wire [31:0] prid_o_dut;
  wire timer_int_o_ref;
  wire timer_int_o_dut;

  integer errors = 0;
  integer samples = 0;
  integer i, j, k, guard, ep;
  reg checking = 0;
  reg [63:0] rnd;

  function automatic [31:0] rand_exc;
    input integer dummy;
    integer z;
    begin
      z = $urandom % 16;
      rand_exc = 32'd0;
      case (z)
        0: rand_exc = 32'h00000001;
        1: rand_exc = 32'h00000008;
        2: rand_exc = 32'h0000000a;
        3: rand_exc = 32'h0000000c;
        4: rand_exc = 32'h0000000d;
        5: rand_exc = 32'h0000000e;
        default: rand_exc = $urandom % 4;
      endcase
    end
  endfunction


  wire [256:0] ref_vec = {data_o_ref, count_o_ref, compare_o_ref, status_o_ref, cause_o_ref, epc_o_ref, config_o_ref, prid_o_ref, timer_int_o_ref};
  wire [256:0] dut_vec = {data_o_dut, count_o_dut, compare_o_dut, status_o_dut, cause_o_dut, epc_o_dut, config_o_dut, prid_o_dut, timer_int_o_dut};

  RefModule r (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_ref), .count_o(count_o_ref), .compare_o(compare_o_ref), .status_o(status_o_ref), .cause_o(cause_o_ref), .epc_o(epc_o_ref), .config_o(config_o_ref), .prid_o(prid_o_ref), .timer_int_o(timer_int_o_ref));
  TopModule d (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_dut), .count_o(count_o_dut), .compare_o(compare_o_dut), .status_o(status_o_dut), .cause_o(cause_o_dut), .epc_o(epc_o_dut), .config_o(config_o_dut), .prid_o(prid_o_dut), .timer_int_o(timer_int_o_dut));

  task check;
    begin
      if (checking) begin
        samples = samples + 1;
        if (ref_vec !== dut_vec) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h", $time, ref_vec, dut_vec);
        end
      end
    end
  endtask

  always @(posedge clk) begin #1; check; end

  initial begin
    clk = 0;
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
    repeat (3) @(posedge clk);
    @(negedge clk);
    rst = 0;
    checking = 1;
    @(posedge clk);
    @(negedge clk); rst = 0; we_i = 1; waddr_i = 5'd9; data_i = 32'd0; excepttype_i = 0;
    @(posedge clk);
    @(negedge clk); we_i = 1; waddr_i = 5'd11; data_i = 32'd3;
    @(posedge clk);
    @(negedge clk); we_i = 0; waddr_i = 5'd0;
    repeat (8) @(posedge clk);
    @(negedge clk); we_i = 1; waddr_i = 5'd12; data_i = 32'h00000002;
    @(posedge clk);
    @(negedge clk); we_i = 1; waddr_i = 5'd13; data_i = 32'hffffffff;
    @(posedge clk);
    @(negedge clk); we_i = 1; waddr_i = 5'd14; data_i = 32'hdeadbeef;
    @(posedge clk);
    @(negedge clk); we_i = 1; waddr_i = 5'd11; data_i = 32'd0;
    @(posedge clk);
    @(negedge clk); we_i = 0;
    @(negedge clk); raddr_i = 5'd12;
    @(negedge clk); raddr_i = 5'd13;
    @(negedge clk); raddr_i = 5'd14;
    @(negedge clk); raddr_i = 5'd11;

    for (i = 0; i < 1200; i = i + 1) begin
      if (i > 0 && (i % 300) == 0) begin
        @(negedge clk); rst = 1;
        @(posedge clk);
        @(posedge clk);
        @(negedge clk); rst = 0;
      end
      @(posedge clk);
      we_i <= $urandom;
      waddr_i <= $urandom;
      raddr_i <= $urandom;
      data_i <= $urandom;
      excepttype_i <= rand_exc(0);
      int_i <= $urandom;
      current_inst_addr_i <= $urandom;
      is_in_delayslot_i <= $urandom;
    end
    @(posedge clk); #2; checking = 0; $finish;
  end

  initial begin
    #5000000 $display("TIMEOUT"); $finish;
  end

  final begin
    $display("Mismatches: %0d in %0d samples", errors, samples);
  end
endmodule
