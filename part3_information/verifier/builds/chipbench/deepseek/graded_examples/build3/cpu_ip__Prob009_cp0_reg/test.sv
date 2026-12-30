`timescale 1ns/1ps
module tb;
  reg clk = 0;
  always #5 clk = ~clk;
  reg rst, we_i, is_in_delayslot_i;
  reg [4:0] waddr_i, raddr_i;
  reg [31:0] data_i, excepttype_i, current_inst_addr_i;
  reg [5:0] int_i;
  wire [31:0] r_data_o, r_count, r_compare, r_status, r_cause, r_epc, r_config, r_prid;
  wire [31:0] d_data_o, d_count, d_compare, d_status, d_cause, d_epc, d_config, d_prid;
  wire r_timer, d_timer;
  integer errors = 0, samples = 0;
  reg check_en = 0;
  integer i, k;
  reg [4:0] rlist [0:6];

  RefModule r(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
    .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
    .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
    .data_o(r_data_o), .count_o(r_count), .compare_o(r_compare), .status_o(r_status),
    .cause_o(r_cause), .epc_o(r_epc), .config_o(r_config), .prid_o(r_prid), .timer_int_o(r_timer));
  TopModule d(.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i),
    .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i),
    .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i),
    .data_o(d_data_o), .count_o(d_count), .compare_o(d_compare), .status_o(d_status),
    .cause_o(d_cause), .epc_o(d_epc), .config_o(d_config), .prid_o(d_prid), .timer_int_o(d_timer));

  task automatic chk;
    begin
      if (check_en) begin
        samples = samples + 1;
        if ({r_data_o, r_count, r_compare, r_status, r_cause, r_epc, r_config, r_prid, r_timer} !==
            {d_data_o, d_count, d_compare, d_status, d_cause, d_epc, d_config, d_prid, d_timer}) begin
          if (errors < 10) $display("MISMATCH at %0t: rst=%b we=%b wa=%0d ra=%0d ex=%h ref=%h/%h/%h/%h/%h/%h/%h/%h/%b dut=%h/%h/%h/%h/%h/%h/%h/%h/%b",
            $time, rst, we_i, waddr_i, raddr_i, excepttype_i,
            r_data_o, r_count, r_compare, r_status, r_cause, r_epc, r_config, r_prid, r_timer,
            d_data_o, d_count, d_compare, d_status, d_cause, d_epc, d_config, d_prid, d_timer);
          errors = errors + 1;
        end
      end
    end
  endtask
  always @(posedge clk) begin #1; chk; end
  always @(negedge clk) begin #1; chk; end

  task automatic write_reg(input [4:0] a, input [31:0] v);
    begin
      @(posedge clk); we_i <= 1; waddr_i <= a; data_i <= v;
      @(posedge clk); we_i <= 0;
    end
  endtask

  task automatic trigger_exc(input [31:0] e, input [31:0] addr, input delay);
    begin
      @(posedge clk);
      excepttype_i <= e; current_inst_addr_i <= addr; is_in_delayslot_i <= delay;
      @(posedge clk);
      excepttype_i <= 0; is_in_delayslot_i <= 0;
    end
  endtask

  initial begin
    rst = 1; we_i = 0; waddr_i = 0; raddr_i = 9; data_i = 0;
    excepttype_i = 0; int_i = 0; current_inst_addr_i = 0; is_in_delayslot_i = 0;
    rlist[0] = 5'd9; rlist[1] = 5'd11; rlist[2] = 5'd12; rlist[3] = 5'd13;
    rlist[4] = 5'd14; rlist[5] = 5'd15; rlist[6] = 5'd16;
    repeat (3) @(posedge clk);
    check_en = 1;
    @(posedge clk); rst <= 0;
    repeat (2) @(posedge clk);
    for (k = 0; k < 7; k = k + 1) begin
      @(posedge clk); raddr_i <= rlist[k];
      repeat (2) @(posedge clk);
    end
    // Timer path
    write_reg(5'd9, 32'd0);
    write_reg(5'd11, 32'd3);
    repeat (8) @(posedge clk);
    // Writable cause bits 23 and 22
    write_reg(5'd12, 32'h10000002);
    write_reg(5'd13, 32'h00C00300);
    @(posedge clk); raddr_i <= 5'd13; repeat (2) @(posedge clk);
    // Exception while EXL already set: cause code must still update
    trigger_exc(32'h8, 32'h100, 0);
    @(posedge clk); raddr_i <= 5'd13; repeat (2) @(posedge clk);
    @(posedge clk); raddr_i <= 5'd14; repeat (2) @(posedge clk);
    // ERET
    trigger_exc(32'hE, 32'h0, 0);
    @(posedge clk); raddr_i <= 5'd12; repeat (2) @(posedge clk);
    // Delay-slot exception
    trigger_exc(32'h8, 32'h200, 1);
    @(posedge clk); raddr_i <= 5'd14; repeat (2) @(posedge clk);
    @(posedge clk); raddr_i <= 5'd13; repeat (2) @(posedge clk);
    trigger_exc(32'hE, 32'h0, 0);
    // Other exception types, no delay slot
    trigger_exc(32'hA, 32'h300, 0);
    @(posedge clk); raddr_i <= 5'd13; repeat (2) @(posedge clk);
    trigger_exc(32'hC, 32'h400, 0);
    @(posedge clk); raddr_i <= 5'd13; repeat (2) @(posedge clk);
    trigger_exc(32'hD, 32'h500, 0);
    @(posedge clk); raddr_i <= 5'd13; repeat (2) @(posedge clk);
    trigger_exc(32'hE, 32'h0, 0);
    // Interrupt
    trigger_exc(32'h1, 32'h600, 0);
    @(posedge clk); raddr_i <= 5'd14; repeat (2) @(posedge clk);
    @(posedge clk); raddr_i <= 5'd13; repeat (2) @(posedge clk);
    // Writes to EPC, STATUS, COMPARE
    write_reg(5'd14, 32'hDEADBEEF);
    write_reg(5'd12, 32'h10000000);
    write_reg(5'd11, 32'd0);
    write_reg(5'd9, 32'd100);
    // Random activity on valid read addresses only
    for (i = 0; i < 400; i = i + 1) begin
      @(posedge clk);
      we_i <= ($urandom % 4 == 0);
      case ($urandom % 7)
        0: waddr_i <= 5'd9; 1: waddr_i <= 5'd11; 2: waddr_i <= 5'd12;
        3: waddr_i <= 5'd13; 4: waddr_i <= 5'd14; default: waddr_i <= 5'd12;
      endcase
      data_i <= $urandom;
      raddr_i <= rlist[$urandom % 7];
      excepttype_i <= (($urandom % 16) == 0) ? (($urandom % 2) ? 32'h1 : 32'h8) : 32'd0;
      int_i <= $urandom;
      current_inst_addr_i <= $urandom;
      is_in_delayslot_i <= $urandom;
    end
    @(posedge clk); we_i <= 0; excepttype_i <= 0; is_in_delayslot_i <= 0;
    repeat (10) @(posedge clk);
    $finish;
  end
  final $display("Mismatches: %0d in %0d samples", errors, samples);
endmodule
