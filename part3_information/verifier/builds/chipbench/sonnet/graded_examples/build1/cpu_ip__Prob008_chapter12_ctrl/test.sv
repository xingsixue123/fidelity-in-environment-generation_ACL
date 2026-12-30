`timescale 1ns/1ps
`default_nettype wire
// Combinational controller: every vector is held for 10 ns, outputs sampled 3 ns and 9 ns after the inputs change.
// new_pc is a don't-care only for a non-zero excepttype_i that is not one of the six listed codes (prompt does not define it;
// the two graded PASS designs both give 0 but a different reading is not rejected). flush/stall are always checked.
module tb;
  reg        rst, s_if, s_id, s_ex, s_mem;
  reg [31:0] exc, epc;
  wire [31:0] pc_ref, pc_dut;
  wire        fl_ref, fl_dut;
  wire [5:0]  st_ref, st_dut;

  RefModule u_ref (.rst(rst), .excepttype_i(exc), .cp0_epc_i(epc), .stallreq_from_if(s_if), .stallreq_from_id(s_id),
                   .stallreq_from_ex(s_ex), .stallreq_from_mem(s_mem), .new_pc(pc_ref), .flush(fl_ref), .stall(st_ref));
  TopModule u_dut (.rst(rst), .excepttype_i(exc), .cp0_epc_i(epc), .stallreq_from_if(s_if), .stallreq_from_id(s_id),
                   .stallreq_from_ex(s_ex), .stallreq_from_mem(s_mem), .new_pc(pc_dut), .flush(fl_dut), .stall(st_dut));

  integer errors = 0, samples = 0;
  reg chk_en = 0;
  wire known = (exc == 32'h1) || (exc == 32'h8) || (exc == 32'ha) || (exc == 32'hc) || (exc == 32'hd) || (exc == 32'he);
  wire pc_dc = !rst && (exc != 32'h0) && !known;
  task automatic compare;
    if (chk_en) begin
      samples++;
      if ((fl_ref !== fl_dut) || (st_ref !== st_dut) || (!pc_dc && (pc_ref !== pc_dut))) begin
        errors++;
        if (errors <= 10)
          $display("MISMATCH t=%0t rst=%b exc=%h epc=%h req(if,id,ex,mem)=%b%b%b%b | pc ref=%h dut=%h flush ref=%b dut=%b stall ref=%b dut=%b",
                   $time, rst, exc, epc, s_if, s_id, s_ex, s_mem, pc_ref, pc_dut, fl_ref, fl_dut, st_ref, st_dut);
      end
    end
  endtask

  task automatic apply(input r, input [31:0] e, input [31:0] p, input [3:0] req);   // req = {if,id,ex,mem}
    begin
      rst = r; exc = e; epc = p; s_if = req[3]; s_id = req[2]; s_ex = req[1]; s_mem = req[0];
      #3 compare;
      #6 compare;
      #1;
    end
  endtask

  reg [31:0] codes [0:255];
  integer ncodes, i, j, k, r, q;
  reg [31:0] pv [0:3];

  task automatic add(input [31:0] c);
    begin codes[ncodes] = c; ncodes = ncodes + 1; end
  endtask

  initial begin
    rst = 1; exc = 0; epc = 0; s_if = 0; s_id = 0; s_ex = 0; s_mem = 0;
    ncodes = 0;
    add(32'h0);
    for (i = 1; i < 32; i++) add(i);                 // 1..31: the six real codes and every near miss
    for (i = 5; i < 32; i++) add(32'h1 << i);        // single high bits
    add(32'h0000_0100); add(32'h0000_0101); add(32'h0000_0108); add(32'h0000_010e); add(32'h0001_0001);
    add(32'h8000_0001); add(32'h8000_0008); add(32'h8000_000a); add(32'h8000_000c); add(32'h8000_000d); add(32'h8000_000e);
    add(32'h0000_0021); add(32'h0000_0028); add(32'h0000_002e); add(32'h0000_00ca); add(32'h0000_008c); add(32'h0000_004d);
    add(32'hffff_ffff); add(32'h7fff_ffff); add(32'hffff_fff8); add(32'hffff_fffe); add(32'h0100_0001);
    pv[0] = 32'h0000_0000; pv[1] = 32'hffff_ffff; pv[2] = 32'h1234_5678; pv[3] = 32'h8000_0004;
    #1 chk_en = 1;

    // directed sequences (history matters for latch-style designs): exception, then back to nothing / stall
    apply(0, 32'h0, 32'h0, 4'b0000);
    apply(0, 32'he, 32'hdead_beef, 4'b0000);
    apply(0, 32'h0, 32'hdead_beef, 4'b0000);
    apply(0, 32'h0, 32'hdead_beef, 4'b0001);
    apply(0, 32'hc, 32'hdead_beef, 4'b0000);
    apply(0, 32'h0, 32'hdead_beef, 4'b1000);
    apply(0, 32'h1, 32'h0, 4'b1111);
    apply(0, 32'h0, 32'h0, 4'b0100);
    apply(0, 32'h8, 32'h0, 4'b0010);
    apply(0, 32'h0, 32'h0, 4'b0000);
    apply(1, 32'he, 32'h4444_4444, 4'b1111);
    apply(0, 32'h0, 32'h0, 4'b0000);
    apply(1, 32'h0, 32'h4444_4444, 4'b1111);
    apply(0, 32'd13, 32'h0, 4'b0000);
    apply(1, 32'h0, 32'h0, 4'b0000);

    // exhaustive over rst x stall requests x code list x a few cp0_epc values
    for (r = 0; r < 2; r++)
      for (q = 0; q < 16; q++)
        for (i = 0; i < ncodes; i++)
          for (j = 0; j < 4; j++)
            apply(r, codes[i], pv[j], q[3:0]);

    // every code in both directions: transitions between all pairs of the six real codes + 0
    for (i = 0; i < 8; i++)
      for (j = 0; j < 8; j++) begin
        k = (i == 0) ? 0 : (i == 1) ? 1 : (i == 2) ? 8 : (i == 3) ? 10 : (i == 4) ? 12 : (i == 5) ? 13 : (i == 6) ? 14 : 2;
        apply(0, k, 32'hcafe_0000 + i, j[3:0]);
        apply(0, 32'h0, 32'hcafe_0000 + j, i[3:0]);
      end

    // random: biased towards the interesting codes, all bits of cp0_epc_i exercised
    for (k = 0; k < 4000; k++) begin
      case ($urandom % 8)
        0: exc = 0;
        1: exc = 1;
        2: exc = 8;
        3: exc = 10 + ($urandom % 5);
        4: exc = $urandom % 32;
        5: exc = $urandom;
        6: exc = 32'h1 << ($urandom % 32);
        default: exc = 0;
      endcase
      apply(($urandom % 10) == 0, exc, $urandom, $urandom);
    end
    // single-signal walk: exactly one input signal changes per step (catches incomplete sensitivity lists / latches)
    apply(0, 32'h0, 32'h0, 4'b0000);
    for (k = 0; k < 6000; k++) begin
      case ($urandom % 8)
        0: rst = ~rst;
        1: s_if = ~s_if;
        2: s_id = ~s_id;
        3: s_ex = ~s_ex;
        4: s_mem = ~s_mem;
        5: epc = $urandom;
        default: begin
          case ($urandom % 8)
            0, 1, 2: exc = 0;
            3: exc = 1;
            4: exc = 8 + 2 * ($urandom % 4);       // 8, a, c, e
            5: exc = 13;
            6: exc = $urandom % 32;
            default: exc = $urandom;
          endcase
        end
      endcase
      if (($urandom % 5) == 0 && rst) rst = 0;       // reset is mostly low
      #3 compare;
      #6 compare;
      #1;
    end
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #50_000_000; $display("TIMEOUT"); $finish; end
endmodule
