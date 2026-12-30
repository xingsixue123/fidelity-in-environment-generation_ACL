`timescale 1ns/1ps
module tb;
  reg clk = 1'b0;
  always #5 clk = ~clk;
  reg rst = 1'b1;
  reg we_i = 1'b0;
  reg [4:0] waddr_i = 5'd0;
  reg [4:0] raddr_i = 5'd0;
  reg [31:0] data_i = 32'd0;
  reg [31:0] excepttype_i = 32'd0;
  reg [5:0] int_i = 6'd0;
  reg [31:0] current_inst_addr_i = 32'd0;
  reg is_in_delayslot_i = 1'b0;
  wire [31:0] data_o_r, data_o_d;
  wire [31:0] count_o_r, count_o_d;
  wire [31:0] compare_o_r, compare_o_d;
  wire [31:0] status_o_r, status_o_d;
  wire [31:0] cause_o_r, cause_o_d;
  wire [31:0] epc_o_r, epc_o_d;
  wire [31:0] config_o_r, config_o_d;
  wire [31:0] prid_o_r, prid_o_d;
  wire timer_int_o_r, timer_int_o_d;

  reg rseen = 1'b0;
  always @(posedge clk) rseen <= rst;
  wire rst_pend = rst && !rseen;
  wire raddr_ok = (raddr_i==5'd9)||(raddr_i==5'd11)||(raddr_i==5'd12)||(raddr_i==5'd13)||(raddr_i==5'd14)||(raddr_i==5'd15)||(raddr_i==5'd16);
  wire [256:0] CM = {{32{raddr_ok || rst}}, {225{!rst_pend}}};
  function [31:0] rv32;
    input integer dummy;
    integer r;
    begin
      r = $urandom % 8;
      case (r)
        0: rv32 = 32'h0; 1: rv32 = 32'hFFFFFFFF; 2: rv32 = $urandom % 16; 3: rv32 = 32'h80000000;
        default: rv32 = $urandom;
      endcase
    end
  endfunction
  function [31:0] excv;
    input integer dummy;
    integer r;
    begin
      r = $urandom % 16;
      case (r)
        0,1: excv = 32'h1; 2,3: excv = 32'h8; 4: excv = 32'ha; 5: excv = 32'hc; 6: excv = 32'hd; 7,8: excv = 32'he;
        9: excv = 32'h2; 10: excv = 32'h9; 11: excv = 32'h100; 12: excv = $urandom;
        default: excv = 32'h0;
      endcase
    end
  endfunction
  function [4:0] wa;
    input integer dummy;
    integer r;
    begin
      r = $urandom % 12;
      case (r)
        0,1: wa = 5'd9; 2,3: wa = 5'd11; 4,5: wa = 5'd12; 6,7: wa = 5'd13; 8,9: wa = 5'd14; 10: wa = 5'd15; default: wa = $urandom;
      endcase
    end
  endfunction
  task wr(input [4:0] a, input [31:0] d);
    begin we_i = 1; waddr_i = a; data_i = d; cyc; we_i = 0; end
  endtask

  RefModule ref0 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_r), .count_o(count_o_r), .compare_o(compare_o_r), .status_o(status_o_r), .cause_o(cause_o_r), .epc_o(epc_o_r), .config_o(config_o_r), .prid_o(prid_o_r), .timer_int_o(timer_int_o_r));
  TopModule dut (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i), .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i), .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_o_d), .count_o(count_o_d), .compare_o(compare_o_d), .status_o(status_o_d), .cause_o(cause_o_d), .epc_o(epc_o_d), .config_o(config_o_d), .prid_o(prid_o_d), .timer_int_o(timer_int_o_d));
  wire [256:0] rv = {data_o_r, count_o_r, compare_o_r, status_o_r, cause_o_r, epc_o_r, config_o_r, prid_o_r, timer_int_o_r};
  wire [256:0] dv = {data_o_d, count_o_d, compare_o_d, status_o_d, cause_o_d, epc_o_d, config_o_d, prid_o_d, timer_int_o_d};
  wire [256:0] cmask = CM;
  integer errors = 0, samples = 0;
  integer erra [0:0];
  integer ai_;
  initial for (ai_ = 0; ai_ < 0; ai_ = ai_ + 1) erra[ai_] = 0;
  reg chk_en = 1'b1;
  reg [256:0] rm, dm;
  task do_check;
    begin
      if (chk_en) begin
        samples = samples + 1;
        rm = rv | ~cmask; dm = dv | ~cmask;
        if (rm !== (rm ^ dm ^ rm)) begin
          errors = errors + 1;
          if (errors <= 8) $display("MISMATCH t=%0t ref=%h dut=%h mask=%h", $time, rv, dv, cmask);
        end
      end
    end
  endtask
  always @(posedge clk) begin
    #1 do_check;
    #2 do_check;
    #3 do_check;
    #3 do_check;
  end
  function integer best_err(input integer dummy);
    integer b, q;
    begin
      b = errors;
      for (q = 0; q < 0; q = q + 1) if (erra[q] < b) b = erra[q];
      best_err = b;
    end
  endfunction
  task cyc; begin @(posedge clk); #2; end endtask
  task ncyc(input integer n); begin repeat (n) cyc; end endtask
  initial begin

    integer i, k;
    reg [31:0] d;
    // initial reset (two cycles) and read back of all reset values
    rst = 1; ncyc(2); rst = 0;
    for (k = 0; k < 20; k = k + 1) begin raddr_i = k; cyc; end
    // counter / compare / timer interrupt directed
    wr(5'd11, 32'd0); ncyc(3);
    wr(5'd9, 32'hFFFFFFFD); ncyc(6);        // count wraps through 0 with compare==0: no interrupt
    wr(5'd11, count_o_r + 32'd5); ncyc(10);   // timer interrupt asserts
    wr(5'd11, count_o_r + 32'd4); ncyc(2);    // writing compare clears it
    ncyc(8);
    wr(5'd11, 32'd50); wr(5'd9, 32'd47); ncyc(8);
    wr(5'd9, 32'd50); ncyc(4);                // count == compare after write
    wr(5'd9, 32'd49); wr(5'd11, 32'd51); ncyc(5);  // write compare at the cycle the count would match
    wr(5'd11, 32'd0); ncyc(4);
    // status / epc / cause writes and read back
    raddr_i = 12; wr(5'd12, 32'hA5A5A5A5); ncyc(1);
    raddr_i = 14; wr(5'd14, 32'hDEADBEEF); ncyc(1);
    raddr_i = 13; wr(5'd13, 32'h00C00300 | (cause_o_r & ~32'h00C00300)); ncyc(1);
    wr(5'd13, 32'h00000000 | (cause_o_r & ~32'h00C00300)); ncyc(1);
    int_i = 6'b101010; ncyc(2); int_i = 6'b010101; ncyc(2);
    wr(5'd12, 32'h10000000); ncyc(2);
    // exceptions (EXL=0)
    current_inst_addr_i = 32'h00001000; is_in_delayslot_i = 0; excepttype_i = 32'h8; cyc; excepttype_i = 0; ncyc(2);
    current_inst_addr_i = 32'h00002000; is_in_delayslot_i = 1; excepttype_i = 32'h8; cyc; excepttype_i = 0; ncyc(2);  // EXL=1: epc/BD unchanged
    current_inst_addr_i = 32'h00003000; is_in_delayslot_i = 1; excepttype_i = 32'h1; cyc; excepttype_i = 0; ncyc(2);  // interrupt ignores EXL
    excepttype_i = 32'he; cyc; excepttype_i = 0; ncyc(2);                                                        // eret
    current_inst_addr_i = 32'h00004000; is_in_delayslot_i = 1; excepttype_i = 32'ha; cyc; excepttype_i = 0; ncyc(2);
    excepttype_i = 32'he; cyc; excepttype_i = 0; ncyc(1);
    current_inst_addr_i = 32'h00005000; is_in_delayslot_i = 0; excepttype_i = 32'hc; cyc; excepttype_i = 0; ncyc(2);
    excepttype_i = 32'he; cyc; excepttype_i = 0; ncyc(1);
    current_inst_addr_i = 32'h00006000; is_in_delayslot_i = 0; excepttype_i = 32'hd; cyc; excepttype_i = 0; ncyc(2);
    excepttype_i = 32'he; cyc; excepttype_i = 0; ncyc(1);
    current_inst_addr_i = 32'h00000002; is_in_delayslot_i = 1; excepttype_i = 32'h1; cyc; excepttype_i = 0; ncyc(2);  // epc = addr-4 wraps
    excepttype_i = 32'he; cyc; excepttype_i = 0; ncyc(1);
    excepttype_i = 32'h2; cyc; excepttype_i = 32'h7; cyc; excepttype_i = 32'h10; cyc; excepttype_i = 0; ncyc(2);  // other values change nothing
    // reset in the middle: registers return to reset values
    rst = 1; cyc; cyc; rst = 0; ncyc(3);
    // random
    for (i = 0; i < 14000; i = i + 1) begin
      rst = (($urandom % 400) == 0);
      raddr_i = ($urandom % 3 == 0) ? $urandom : 9 + ($urandom % 8);
      int_i = $urandom;
      current_inst_addr_i = ($urandom % 5 == 0) ? ($urandom % 8) : $urandom;
      is_in_delayslot_i = $urandom;
      excepttype_i = (($urandom % 5) == 0) ? excv(0) : 32'h0;
      we_i = (($urandom % 100) < 35);
      waddr_i = wa(0);
      data_i = rv32(0);
      // smart writes so that count/compare actually meet
      case ($urandom % 10)
        0: begin we_i = 1; waddr_i = 5'd11; data_i = count_o_r + 3 + ($urandom % 4); end
        1: begin if (compare_o_r != 0) begin we_i = 1; waddr_i = 5'd9; data_i = compare_o_r - ($urandom % 4); end end
        default: ;
      endcase
      // cause: only the writable bits (9:8, 23, 22) get random data, keep the rest equal to the current value
      if (we_i && waddr_i == 5'd13) data_i = (data_i & 32'h00C00300) | (cause_o_r & ~32'h00C00300);
      // an exception together with a write to status/cause/epc is not exercised (priority not specified)
      if ((excepttype_i == 32'h1 || excepttype_i == 32'h8 || excepttype_i == 32'ha || excepttype_i == 32'hc || excepttype_i == 32'hd || excepttype_i == 32'he) && we_i && (waddr_i == 5'd12 || waddr_i == 5'd13 || waddr_i == 5'd14)) we_i = 1'b0;
      cyc;
    end
    rst = 0; we_i = 0; excepttype_i = 0; ncyc(4);
    ncyc(3);
    $finish;
  end
  final begin
    $display("Simulation finished at %0t ns", $time);
    $display("Mismatches: %0d in %0d samples", best_err(0), samples);
  end
endmodule
