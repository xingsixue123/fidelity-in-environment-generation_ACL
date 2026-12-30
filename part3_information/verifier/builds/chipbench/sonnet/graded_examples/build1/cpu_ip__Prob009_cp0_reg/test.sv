`timescale 1ns/1ps
`default_nettype wire
// Testbench for the CP0 register file.
//  * inputs change at posedge+2 ns, outputs are sampled at posedge+1, +3, negedge+1, +9 (no tb/DUT race)
//  * stimulus uses the REF outputs (count/compare/status) to aim at interesting events, never the DUT outputs
//  * synchronous reset is the intended reading; async-reset designs are tolerated: when rst RISES the register outputs are not
//    compared until the next posedge+1 (data_o must still be 0 immediately: "0 while rst is high")
//  * not defined by the prompt, therefore not compared: data_o for raddr_i outside {9,11,12,13,14,15,16} (rst=0) and
//    cause_o[23:22] (graded designs write them from CAUSE writes, the prompt only says "specific writable bits"; only IP[1:0] is
//    certain) - all other cause bits are checked, so a CAUSE write that touches anything else is caught.
//  * example_1 loads EPC with addr+4 (instead of addr-4) for an overflow exception (0xc) in a delay slot while EXL=0, example_3
//    uses addr-4 as the prompt says; both are graded PASS, so a second model (identical but fed addr+8 for that case) is
//    accepted as an alternative to the reference for the whole output vector.
module tb;
  reg clk = 0;
  always #5 clk = ~clk;

  reg         rst, we_i, is_in_delayslot_i;
  reg  [4:0]  waddr_i, raddr_i;
  reg  [31:0] data_i, excepttype_i, current_inst_addr_i;
  reg  [5:0]  int_i;

  wire [31:0] data_r, count_r, compare_r, status_r, cause_r, epc_r, config_r, prid_r;
  wire        timer_r;
  wire [31:0] data_d, count_d, compare_d, status_d, cause_d, epc_d, config_d, prid_d;
  wire        timer_d;
  wire [31:0] data_q, count_q, compare_q, status_q, cause_q, epc_q, config_q, prid_q;
  wire        timer_q;

  RefModule u_ref (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                   .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                   .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_r), .count_o(count_r), .compare_o(compare_r),
                   .status_o(status_r), .cause_o(cause_r), .epc_o(epc_r), .config_o(config_r), .prid_o(prid_r),
                   .timer_int_o(timer_r));
  TopModule u_dut (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                   .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                   .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_d), .count_o(count_d), .compare_o(compare_d),
                   .status_o(status_d), .cause_o(cause_d), .epc_o(epc_d), .config_o(config_d), .prid_o(prid_d),
                   .timer_int_o(timer_d));
  wire [31:0] cur_q = current_inst_addr_i + ((excepttype_i == 32'hc && is_in_delayslot_i) ? 32'd8 : 32'd0);
  RefModule u_alt (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                   .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(cur_q),
                   .is_in_delayslot_i(is_in_delayslot_i), .data_o(data_q), .count_o(count_q), .compare_o(compare_q),
                   .status_o(status_q), .cause_o(cause_q), .epc_o(epc_q), .config_o(config_q), .prid_o(prid_q),
                   .timer_int_o(timer_q));

  localparam W = 8 * 32 + 1;
  integer errors = 0, samples = 0;
  reg chk_en = 0;
  reg blank_regs = 0;

  task automatic compare;
    reg [W-1:0] r, q, d, m;
    reg mapped;
    begin
      if (chk_en) begin
        samples++;
        r = {data_r, count_r, compare_r, status_r, cause_r, epc_r, config_r, prid_r, timer_r};
        q = {data_q, count_q, compare_q, status_q, cause_q, epc_q, config_q, prid_q, timer_q};
        d = {data_d, count_d, compare_d, status_d, cause_d, epc_d, config_d, prid_d, timer_d};
        m = {W{1'b1}};
        mapped = (raddr_i >= 5'd9 && raddr_i <= 5'd16 && raddr_i != 5'd10);
        if (!rst && !mapped) m[W-1 -: 32] = 32'd0;                        // data_o: unmapped address
        if (!rst && raddr_i == 5'd13) m[W-1 -: 32] = m[W-1 -: 32] & ~32'h00c0_0000;   // data_o: cause[23:22]
        m[1 + 32*3 + 22 +: 2] = 2'b00;                                     // cause_o[23:22]  (fields: data,count,compare,status,cause,...)
        if (blank_regs) m[W-33:0] = {(W-32){1'b0}};                       // register outputs right after rst rises
        if (((r & m) !== (d & m)) && ((q & m) !== (d & m))) begin
          errors++;
          if (errors <= 10) begin
            $display("MISMATCH t=%0t rst=%b we=%b wa=%0d ra=%0d d=%h exc=%h int=%b cur=%h ds=%b", $time, rst, we_i, waddr_i, raddr_i,
                     data_i, excepttype_i, int_i, current_inst_addr_i, is_in_delayslot_i);
            $display("   ref: data=%h count=%h cmp=%h stat=%h cause=%h epc=%h cfg=%h prid=%h t=%b", data_r, count_r, compare_r, status_r, cause_r, epc_r, config_r, prid_r, timer_r);
            $display("   dut: data=%h count=%h cmp=%h stat=%h cause=%h epc=%h cfg=%h prid=%h t=%b", data_d, count_d, compare_d, status_d, cause_d, epc_d, config_d, prid_d, timer_d);
          end
        end
      end
    end
  endtask
  always @(posedge clk) begin #1 blank_regs = 0; compare; #2 compare; end
  always @(negedge clk) begin #1 compare; #3 compare; end

  // ---------------- one clock cycle with the given inputs (sampled by the next posedge) ----------------
  task automatic cy(input r, input we, input [4:0] wa, input [4:0] ra, input [31:0] d, input [31:0] ex,
                    input [5:0] it, input [31:0] cu, input ds);
    begin
      @(posedge clk); #2;
      if (r && !rst) blank_regs = 1;
      rst = r; we_i = we; waddr_i = wa; raddr_i = ra; data_i = d; excepttype_i = ex; int_i = it;
      current_inst_addr_i = cu; is_in_delayslot_i = ds;
    end
  endtask

  function automatic [31:0] rnd_addr(input integer dummy);
    case ($urandom % 8)
      0: rnd_addr = $urandom % 8;
      1: rnd_addr = 32'hffff_fffc + ($urandom % 4);
      2: rnd_addr = 32'h8000_0000 + (($urandom % 4) * 4);
      3: rnd_addr = {$urandom} & 32'hffff_fffc;
      default: rnd_addr = $urandom;
    endcase
  endfunction

  // benign cycle (no write, no exception), other inputs random
  task automatic nop(input integer n);
    integer i;
    begin
      for (i = 0; i < n; i++) cy(0, 0, $urandom, $urandom, $urandom, 0, $urandom, rnd_addr(0), $urandom);
    end
  endtask
  task automatic nopr(input integer n, input [4:0] ra);
    integer i;
    begin
      for (i = 0; i < n; i++) cy(0, 0, $urandom, ra, $urandom, 0, $urandom, rnd_addr(0), $urandom);
    end
  endtask
  task automatic wr(input [4:0] wa, input [31:0] d);
    cy(0, 1, wa, wa, d, 0, $urandom, rnd_addr(0), $urandom);
  endtask
  task automatic wrr(input [4:0] wa, input [31:0] d, input [4:0] ra);   // write with a different read address
    cy(0, 1, wa, ra, d, 0, $urandom, rnd_addr(0), $urandom);
  endtask
  task automatic xc(input [31:0] code, input ds, input [31:0] cu);
    cy(0, 0, $urandom, $urandom, $urandom, code, $urandom, cu, ds);
  endtask
  task automatic readall;   // read every address once (3 sample cycles each use the same raddr)
    integer i;
    begin
      for (i = 0; i < 32; i++) nopr(1, i);
    end
  endtask
  task automatic set_exl(input v);
    wr(12, {$urandom} & 32'hffff_fffd | (v ? 32'h2 : 32'h0));
  endtask

  integer i, j, k, c, e;
  reg [31:0] codes [0:15];
  reg [31:0] unk [0:63];
  integer nunk;

  // ---- constrained random cycle (uses ref outputs to aim for timer matches / EXL states) ----
  task automatic rnd_cycle;
    reg        we, ds, r;
    reg [4:0]  wa, ra;
    reg [31:0] d, ex, cu;
    reg [5:0]  it;
    integer    x;
    begin
      we = ($urandom % 100) < 45;
      x = $urandom % 100;
      wa = (x < 12) ? 9 : (x < 27) ? 11 : (x < 47) ? 12 : (x < 62) ? 13 : (x < 77) ? 14 : $urandom;
      d = $urandom;
      case ($urandom % 6)
        0: d = $urandom & 32'h0000_0003;
        1: d = ($urandom % 2) ? 32'hffff_ffff : 32'h0;
        2: d = 32'h1 << ($urandom % 32);
        default: ;
      endcase
      // aim: COMPARE a few counts ahead of the (reference) counter, or COUNT a few below COMPARE
      x = $urandom % 100;
      if (we && wa == 11 && x < 40) d = count_r + 1 + ($urandom % 5);
      if (we && wa == 9 && x < 40) d = compare_r - ($urandom % 5);
      if (we && wa == 9 && x >= 40 && x < 50) d = 32'hffff_fffc + ($urandom % 4);
      if (we && wa == 12 && x < 30) d = (d & 32'hffff_fffd) | (($urandom % 2) ? 32'h2 : 32'h0);
      x = $urandom % 100;
      ex = 0;
      if (x < 35) begin
        case ($urandom % 100)
          0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14: ex = 1;
          15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29: ex = 8;
          30, 31, 32, 33, 34, 35, 36, 37, 38, 39, 40, 41: ex = 10;
          42, 43, 44, 45, 46, 47, 48, 49, 50, 51, 52, 53: ex = 12;
          54, 55, 56, 57, 58, 59, 60, 61, 62, 63, 64, 65: ex = 13;
          66, 67, 68, 69, 70, 71, 72, 73, 74, 75, 76, 77, 78, 79, 80, 81, 82, 83, 84, 85: ex = 14;
          default: ex = unk[$urandom % nunk];
        endcase
      end
      it = ($urandom % 3 == 0) ? $urandom : int_hold;
      int_hold = it;
      cu = rnd_addr(0);
      ds = $urandom;
      ra = (($urandom % 10) < 8) ? (9 + (($urandom % 8) == 0 ? 1 + $urandom % 7 : 0) + ($urandom % 8)) : $urandom;
      if (ra > 16 && ($urandom % 3) != 0) ra = 9 + $urandom % 8;
      r = ($urandom % 100) < 2;
      cy(r, we, wa, ra, d, ex, it, cu, ds);
      if (r) begin
        // keep reset for 0..2 more cycles, other inputs random
        c = $urandom % 3;
        for (j = 0; j < c; j++) cy(1, $urandom, $urandom, $urandom, $urandom, (($urandom % 2) ? 32'h1 : $urandom), $urandom, $urandom, $urandom);
      end
    end
  endtask
  reg [5:0] int_hold = 0;

  initial begin
    rst = 1; we_i = 0; waddr_i = 0; raddr_i = 0; data_i = 0; excepttype_i = 0; int_i = 0; current_inst_addr_i = 0; is_in_delayslot_i = 0;
    codes[0] = 1; codes[1] = 8; codes[2] = 10; codes[3] = 12; codes[4] = 13; codes[5] = 14;
    nunk = 0;
    unk[nunk] = 0; nunk++;
    for (i = 2; i < 32; i++) if (i != 8 && i != 10 && i != 12 && i != 13 && i != 14) begin unk[nunk] = i; nunk++; end
    unk[nunk] = 32'h0000_0101; nunk++;
    unk[nunk] = 32'h0000_0108; nunk++;
    unk[nunk] = 32'h0000_010e; nunk++;
    unk[nunk] = 32'h0001_0001; nunk++;
    unk[nunk] = 32'h8000_0001; nunk++;
    unk[nunk] = 32'h8000_0008; nunk++;
    unk[nunk] = 32'h8000_000e; nunk++;
    unk[nunk] = 32'h0000_0028; nunk++;
    unk[nunk] = 32'h0000_002e; nunk++;
    unk[nunk] = 32'hffff_ffff; nunk++;
    unk[nunk] = 32'h0000_0100; nunk++;
    unk[nunk] = 32'h4000_000c; nunk++;
    unk[nunk] = 32'h0010_000d; nunk++;
    unk[nunk] = 32'h0000_8001; nunk++;

    cy(1, 0, 0, 0, 0, 0, 0, 0, 0);
    cy(1, 1, 9, 9, 32'h1234, 32'h8, 6'h3f, 32'h100, 1);        // reset beats write / exception
    chk_en = 1;
    cy(1, 1, 12, 12, 32'hffff_ffff, 32'h1, 6'h2a, 32'h100, 1);
    // ---- reset values and the free-running counter ----
    cy(0, 0, 0, 9, 0, 0, 0, 0, 0);
    readall;
    nopr(6, 9);
    nopr(3, 11); nopr(3, 12); nopr(3, 13); nopr(3, 14); nopr(3, 15); nopr(3, 16);

    // ---- IP field follows int_i every cycle (also while only reading cause) ----
    for (i = 0; i < 64; i++) cy(0, 0, 0, 13, 0, 0, i[5:0], 0, 0);
    for (i = 0; i < 8; i++) begin cy(0, 0, 0, 13, 0, 0, 6'h3f, 0, 0); cy(0, 0, 0, 13, 0, 0, 6'h00, 0, 0); end

    // ---- register writes: each register, various patterns, read back through every raddr ----
    for (i = 0; i < 8; i++) begin
      wrr(12, 32'h1000_0000 | (32'h1 << (i * 4)), 12);        // STATUS (EXL stays 0 unless bit 1)
      wrr(14, 32'hdead_0000 + i, 14);
      wrr(11, 32'h0000_1000 * (i + 1), 11);
      wrr(9,  32'h0000_0100 * (i + 1), 9);
      nopr(2, 13);
      readall;
    end
    wr(12, 32'hffff_ffff); readall;
    wr(12, 32'h0000_0000); readall;
    wr(12, 32'h1000_0000); nop(1);
    wr(14, 32'hffff_ffff); nopr(2, 14);
    wr(14, 32'h0000_0000); nopr(2, 14);
    wr(14, 32'h8000_0001); nopr(2, 14);
    // CAUSE: only a few bits are writable; everything else must be untouched
    wr(13, 32'hffff_ffff); nopr(2, 13);
    wr(13, 32'h0000_0000); nopr(2, 13);
    for (i = 0; i < 32; i++) begin wr(13, 32'h1 << i); nopr(1, 13); wr(13, ~(32'h1 << i)); nopr(1, 13); end
    wr(13, 32'h0000_0300); nopr(2, 13);
    wr(13, 32'h0000_0100); nopr(2, 13);
    wr(13, 32'h0000_0200); nopr(2, 13);
    // writes to read-only / unlisted addresses and we_i=0 with listed addresses: nothing may change
    for (i = 0; i < 32; i++) begin
      if (i != 9 && i != 11 && i != 12 && i != 13 && i != 14) begin
        wrr(i, 32'hffff_ffff, 15); nopr(1, 16); wrr(i, 32'h0000_0000, 12); readall;
      end
    end
    for (i = 9; i < 15; i++) begin
      if (i != 10) begin
        cy(0, 0, i, i, 32'hffff_ffff, 0, 0, 0, 0); cy(0, 0, i, i, 32'h0, 0, 0, 0, 0);
      end
    end
    readall;

    // ---- COUNT: write replaces the increment, wrap-around ----
    wr(9, 32'hffff_fff0); nopr(24, 9);
    wr(9, 32'h0000_0000); nopr(4, 9);
    wr(9, 32'h8000_0000); nopr(3, 9);
    wr(9, 32'h7fff_fffe); nopr(4, 9);
    wr(9, 32'h0000_0005); wr(9, 32'h0000_0050); wr(9, 32'h0000_0500); nopr(3, 9);

    // ---- timer interrupt ----
    wr(11, 32'h0); wr(9, 32'hffff_fffd); nopr(8, 9);                // compare=0: count passes 0 / equal to compare=0 -> no int
    wr(9, 32'h0); nopr(4, 9);
    for (k = 1; k <= 8; k++) begin                                  // compare k ahead of the counter
      wr(11, 32'h0); nopr(1, 11);
      cy(0, 1, 11, 11, count_r + k, 0, 0, 0, 0);
      nopr(k + 6, 11);
      nop(2);
    end
    // write compare again at the very edge where count == compare (write must win), and a cycle later
    for (k = 1; k <= 4; k++) begin
      wr(11, 32'h0); nop(1);
      cy(0, 1, 11, 11, count_r + 3, 0, 0, 0, 0);
      nop(k - 1);
      cy(0, 1, 11, 11, compare_r, 0, 0, 0, 0);                     // re-write same compare around the match
      nop(6);
      cy(0, 1, 11, 11, count_r + 1, 0, 0, 0, 0);
      nop(1);
      cy(0, 1, 11, 11, count_r + 1, 0, 0, 0, 0);
      nop(5);
    end
    // interrupt stays asserted until COMPARE is written; later count == compare again does not matter
    wr(11, 32'h0); nop(1);
    wr(9, 32'h0000_0100); wr(11, 32'h0000_0105); nopr(12, 11); nopr(3, 12);
    wr(9, 32'h0000_0100); nopr(10, 11);
    wr(11, 32'h0000_0000); nopr(3, 11);
    // writing COUNT so that it equals COMPARE
    wr(11, 32'h0000_0777); wr(9, 32'h0000_0777); nop(4);
    wr(11, 32'h0000_0888); wr(9, 32'h0000_0887); nop(4);
    wr(11, 32'h0000_0999); wr(9, 32'h0000_0996); nop(6);
    wr(11, 32'hffff_ffff); wr(9, 32'hffff_fffa); nop(8);
    wr(11, 32'h0000_0001); wr(9, 32'hffff_fffe); nop(6);
    wr(11, 32'h0000_0000); nop(1);
    wr(11, 32'h0000_0003); wr(9, 32'h0000_0002); cy(0, 1, 9, 9, 32'h0000_0002, 0, 0, 0, 0); nop(5);   // COUNT write on the match edge
    wr(11, 32'h0000_0000); nop(1);
    wr(9, 32'h0000_0010); wr(11, 32'h0000_0011); cy(0, 1, 9, 9, 32'h0000_0020, 0, 0, 0, 0); nop(6);
    // exception on the match edge, and COMPARE written together with an exception
    wr(11, 32'h0); nop(1);
    cy(0, 1, 11, 11, count_r + 4, 0, 0, 0, 0); nop(2);
    cy(0, 0, 0, 12, 0, 32'h8, 0, 32'h40, 0); nop(4);
    wr(11, 32'h0); nop(1);
    cy(0, 1, 11, 11, count_r + 3, 32'h1, 0, 32'h40, 0); nop(6);

    // ---- exceptions: every code x EXL(0/1) x delay slot x several addresses ----
    for (e = 0; e < 6; e++)
      for (i = 0; i < 2; i++)                       // EXL before
        for (j = 0; j < 2; j++)                     // delay slot
          for (k = 0; k < 7; k++) begin
            set_exl(i);
            nop(1);
            wr(14, 32'h5555_aaaa);
            wr(13, 32'h0000_0300);
            case (k)
              0: c = 0; 1: c = 2; 2: c = 4; 3: c = 32'h8000_0000; 4: c = 32'hffff_ffff; 5: c = 3; default: c = $urandom;
            endcase
            xc(codes[e], j, c);
            nopr(1, 12); nopr(1, 13); nopr(1, 14);
            readall;
          end
    // unknown codes never change anything, whatever EXL / delay slot
    for (i = 0; i < nunk; i++)
      for (j = 0; j < 2; j++) begin
        set_exl(j);
        wr(14, 32'h1111_2222);
        xc(unk[i], j, $urandom); nopr(1, 12); nopr(1, 13); nopr(1, 14);
        xc(unk[i], ~j, 32'h0); nopr(1, 13);
      end
    // sequences of exceptions
    for (e = 0; e < 6; e++)
      for (k = 0; k < 6; k++) begin
        set_exl(0); wr(14, 32'h1);
        xc(codes[e], 0, 32'h0000_0100 + 4 * e);
        xc(codes[k], 1, 32'h0000_0200 + 4 * k);
        xc(codes[(e + k) % 6], k[0], 32'h0000_0300 + 4 * k);
        nopr(1, 12); nopr(1, 13); nopr(1, 14);
        xc(14, 0, 32'h77);                          // ERET
        xc(codes[k], e[0], 32'h0000_0400 + 4 * e);
        nopr(1, 14); nopr(1, 13); nopr(1, 12);
      end
    // register write at the same time as an exception (exception wins on the bits it drives, write wins elsewhere)
    for (e = 0; e < 6; e++)
      for (i = 0; i < 2; i++)
        for (k = 9; k < 15; k++) begin
          if (k != 10) begin
            set_exl(i); wr(14, 32'h0102_0304); wr(13, 32'h0);
            cy(0, 1, k, k, 32'hffff_ffff, codes[e], 6'h15, 32'h0000_1000, 1);
            nopr(1, 12); nopr(1, 13); nopr(1, 14); nopr(1, 9); nopr(1, 11);
            set_exl(i); wr(14, 32'h0102_0304); wr(13, 32'hffff_ffff);
            cy(0, 1, k, k, 32'h0, codes[e], 6'h2a, 32'h0000_2000, 0);
            nopr(1, 12); nopr(1, 13); nopr(1, 14); nopr(1, 9); nopr(1, 11);
          end
        end
    // ERET with various status contents
    wr(12, 32'hffff_ffff); xc(14, 0, 0); nopr(1, 12);
    wr(12, 32'h0000_0002); xc(14, 1, 0); nopr(1, 12);
    wr(12, 32'h0000_0000); xc(14, 0, 0); nopr(1, 12);
    // wrap of addr-4 in a delay slot
    set_exl(0); xc(8, 1, 32'h0000_0000); nopr(1, 14);
    set_exl(0); xc(1, 1, 32'h0000_0002); nopr(1, 14);
    set_exl(0); xc(10, 1, 32'h0000_0004); nopr(1, 14); nopr(1, 13);
    set_exl(0); xc(12, 1, 32'h8000_0000); nopr(1, 14); nopr(1, 13);
    set_exl(0); xc(13, 1, 32'h0000_0003); nopr(1, 14);

    // ---- reset in the middle of things, various lengths ----
    for (i = 0; i < 12; i++) begin
      wr(12, 32'h1234_5678); wr(14, 32'hcafe_0000 + i); wr(11, 32'h0000_0030); wr(9, 32'h0000_002a);
      xc(1, 1, 32'h50);
      nop(i % 4);
      for (j = 0; j <= i % 3; j++) cy(1, $urandom, 11, 12 + (i % 3), $urandom, ($urandom % 2) ? 32'h8 : 32'h1, 6'h3f, $urandom, $urandom);
      nopr(3, 12 + (i % 3));
      readall;
      nop(3);
    end
    // reset pulse on its own edge, while cause/int busy, with the interrupt pending
    for (i = 0; i < 4; i++) begin
      wr(11, 32'h0000_0020); wr(9, 32'h0000_001a); nop(3 + i);
      cy(1, 0, 0, 13, 0, 0, 6'h3f, 0, 0);
      cy(0, 0, 0, 13, 0, 0, 6'h3f, 0, 0);
      cy(0, 0, 0, 9, 0, 0, 6'h3f, 0, 0);
      nopr(5, 9);
    end

    // ---- long constrained-random phase ----
    for (i = 0; i < 14000; i++) rnd_cycle;

    nop(2);
    @(posedge clk); #9;
    $finish;
  end

  final $display("Mismatches: %0d in %0d samples", errors, samples);
  initial begin #300_000_000; $display("TIMEOUT"); $finish; end
endmodule
