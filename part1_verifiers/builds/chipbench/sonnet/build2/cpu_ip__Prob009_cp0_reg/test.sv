module tb;
    reg clk = 0;
    always #5 clk = ~clk;                  // posedges at 5, 15, 25, ...

    reg         rst = 1;
    reg         we_i = 0;
    reg  [4:0]  waddr_i = 0;
    reg  [4:0]  raddr_i = 0;
    reg  [31:0] data_i = 0;
    reg  [31:0] excepttype_i = 0;
    reg  [5:0]  int_i = 0;
    reg  [31:0] current_inst_addr_i = 0;
    reg         is_in_delayslot_i = 0;

    wire [31:0] data_o_r, count_o_r, compare_o_r, status_o_r, cause_o_r, epc_o_r, config_o_r, prid_o_r;
    wire        timer_int_o_r;
    wire [31:0] data_o_d, count_o_d, compare_o_d, status_o_d, cause_o_d, epc_o_d, config_o_d, prid_o_d;
    wire        timer_int_o_d;

    RefModule good1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_r), .count_o(count_o_r), .compare_o(compare_o_r), .status_o(status_o_r), .cause_o(cause_o_r),
        .epc_o(epc_o_r), .config_o(config_o_r), .prid_o(prid_o_r), .timer_int_o(timer_int_o_r));
    TopModule top_module1 (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
        .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
        .is_in_delayslot_i(is_in_delayslot_i),
        .data_o(data_o_d), .count_o(count_o_d), .compare_o(compare_o_d), .status_o(status_o_d), .cause_o(cause_o_d),
        .epc_o(epc_o_d), .config_o(config_o_d), .prid_o(prid_o_d), .timer_int_o(timer_int_o_d));




    integer errors = 0, samples = 0;
    integer e_data = 0, e_count = 0, e_cmp = 0, e_stat = 0, e_cause = 0, e_epc = 0, e_cfg = 0, e_prid = 0, e_tint = 0;
    integer seed = 32'h5eed1234;
    reg     rst_prev = 0;
    integer ntimer = 0, nexc = 0;

    // bits 23:22 of CAUSE: which bits are software writable is not specified (masked)
    localparam [31:0] CAUSE_MASK = 32'hff3fffff;
    // cause[15:10] (IP) follow int_i: sampled at the edge (reference) or combinational -> not compared at the pre-edge sample (B) nor while rst is high
    localparam [31:0] CAUSE_IP = 32'h0000fc00;
    // Writes to CAUSE only carry non-zero data in bits [9:8] (software writable) and in the hardware-owned fields
    // (BD [31], IP [15:10], ExcCode [6:2], which must ignore writes); all other bits are written as 0 because the prompt does not say
    // which further bits may be writable.
    localparam [31:0] CAUSE_WDATA_MASK = 32'h8000ff7c;

    function automatic bit raddr_defined(input [4:0] a);
        begin
            raddr_defined = (a == 5'd9) || (a == 5'd11) || (a == 5'd12) || (a == 5'd13) ||
                            (a == 5'd14) || (a == 5'd15) || (a == 5'd16);
        end
    endfunction

    task automatic check(input integer which, input bit only_data);
        bit bad, b;
        reg [31:0] dm;
        begin
            samples = samples + 1;
            bad = 0;
            // data_o: 0 while rst is high; otherwise only for the defined register numbers
            if (rst || raddr_defined(raddr_i)) begin
                dm = (!rst && raddr_i == 5'd13) ? (CAUSE_MASK & ((which || rst) ? ~CAUSE_IP : 32'hffffffff)) : 32'hffffffff;
                if ((data_o_r & dm) !== (data_o_d & dm)) begin e_data = e_data + 1; bad = 1; end
            end
            if (!only_data) begin
                if (count_o_r   !== count_o_d)   begin e_count = e_count + 1; bad = 1; end
                if (compare_o_r !== compare_o_d) begin e_cmp   = e_cmp   + 1; bad = 1; end
                if (status_o_r  !== status_o_d)  begin e_stat  = e_stat  + 1; bad = 1; end
                if ((cause_o_r & CAUSE_MASK & ((which || rst) ? ~CAUSE_IP : 32'hffffffff)) !== (cause_o_d & CAUSE_MASK & ((which || rst) ? ~CAUSE_IP : 32'hffffffff))) begin e_cause = e_cause + 1; bad = 1; end
                if (epc_o_r     !== epc_o_d)     begin e_epc   = e_epc   + 1; bad = 1; end
                if (config_o_r  !== config_o_d)  begin e_cfg   = e_cfg   + 1; bad = 1; end
                if (prid_o_r    !== prid_o_d)    begin e_prid  = e_prid  + 1; bad = 1; end
                if (timer_int_o_r !== timer_int_o_d) begin e_tint = e_tint + 1; bad = 1; end
            end
            if (timer_int_o_r === 1'b1) ntimer = ntimer + 1;
            if (bad) begin
                errors = errors + 1;
                if (errors <= 10) begin
                    $display("MISMATCH t=%0t sample %s rst=%b we=%b waddr=%0d raddr=%0d exc=%h", $time, which ? "B" : "A", rst, we_i, waddr_i, raddr_i, excepttype_i);
                    $display("   ref: data=%h cnt=%h cmp=%h st=%h cause=%h epc=%h cfg=%h prid=%h tint=%b", data_o_r, count_o_r, compare_o_r, status_o_r, cause_o_r, epc_o_r, config_o_r, prid_o_r, timer_int_o_r);
                    $display("   dut: data=%h cnt=%h cmp=%h st=%h cause=%h epc=%h cfg=%h prid=%h tint=%b", data_o_d, count_o_d, compare_o_d, status_o_d, cause_o_d, epc_o_d, config_o_d, prid_o_d, timer_int_o_d);
                end
            end
        end
    endtask

    // called at P+3 with the new inputs applied
    task automatic step;
        begin
            #5;
            // an asynchronous-reset design reacts at once when rst rises: then only data_o (comb, 0 while rst) is compared
            check(1, rst && !rst_prev);
            @(posedge clk);
            #2 check(0, 1'b0);
            #1;
            rst_prev = rst;
        end
    endtask

    task automatic cyc(input r, input we, input [4:0] wa, input [4:0] ra, input [31:0] d,
                       input [31:0] ex, input [5:0] iv, input [31:0] ia, input ds);
        begin
            rst = r; we_i = we; waddr_i = wa; raddr_i = ra; data_i = (we && wa == 5'd13) ? (d & CAUSE_WDATA_MASK) : d;
            excepttype_i = ex; int_i = iv; current_inst_addr_i = ia; is_in_delayslot_i = ds;
            step;
        end
    endtask

    // quiet cycle: no write, no exception, read register ra
    task automatic rd(input [4:0] ra);
        cyc(0, 0, $random(seed), ra, $random(seed), 32'h0, int_i, $random(seed), $random(seed));
    endtask

    task automatic wr(input [4:0] wa, input [31:0] d, input [4:0] ra);
        cyc(0, 1, wa, ra, d, 32'h0, int_i, $random(seed), $random(seed));
    endtask

    task automatic exc(input [31:0] ex, input [31:0] ia, input ds, input [4:0] ra);
        cyc(0, 0, $random(seed), ra, $random(seed), ex, int_i, ia, ds);
    endtask

    task automatic read_all;
        integer r;
        begin
            for (r = 0; r < 32; r = r + 1) rd(r[4:0]);
        end
    endtask

    function automatic [31:0] rnd_special(input integer dummy);
        integer r;
        begin
            r = $unsigned($random(seed)) % 8;
            case (r)
                0: rnd_special = 32'h0;
                1: rnd_special = 32'hffffffff;
                2: rnd_special = 32'h80000000;
                3: rnd_special = $unsigned($random(seed)) % 8;
                4: rnd_special = 32'h00000002;
                default: rnd_special = $random(seed);
            endcase
        end
    endfunction

    function automatic bit handled_exc(input [31:0] e);
        handled_exc = (e == 32'h1) || (e == 32'h8) || (e == 32'ha) || (e == 32'hc) || (e == 32'hd) || (e == 32'he);
    endfunction

    function automatic [31:0] pick_exc(input integer dummy);
        integer r;
        begin
            r = $unsigned($random(seed)) % 20;
            case (r)
                0, 1, 2, 3, 4, 5, 6, 7, 8, 9: pick_exc = 32'h0;
                10: pick_exc = 32'h1;
                11: pick_exc = 32'h8;
                12: pick_exc = 32'ha;
                13: pick_exc = 32'hc;
                14: pick_exc = 32'hd;
                15: pick_exc = 32'he;
                16: pick_exc = 32'h2 + ($unsigned($random(seed)) % 6);      // 2..7 (not handled)
                17: pick_exc = 32'h9 + 2 * ($unsigned($random(seed)) % 2) + ($unsigned($random(seed)) % 2) * 4; // 9, 11, 13? -> filtered below
                18: pick_exc = 32'h1 << ($unsigned($random(seed)) % 32);
                default: pick_exc = $random(seed);
            endcase
            // values that alias a handled code only in the low bits must stay unhandled:
            if (r == 17 && handled_exc(pick_exc)) pick_exc = 32'hf;
            if (r == 19 && handled_exc(pick_exc)) pick_exc = pick_exc | 32'h100;
        end
    endfunction

    integer n, i, j, k, d0;
    reg [31:0] v, ex, ia, dd;
    reg [4:0] wa, ra;
    reg we, ds, r;
    integer rst_left;

    initial begin
        @(posedge clk); #3;          // first edge has sampled rst=1 (t=8 = P+3)
        // ---- reset: 3 edges ----
        cyc(1, 0, 0, 0, 0, 0, 0, 0, 0);
        cyc(1, 1, 5'd12, 5'd12, 32'hffffffff, 32'h8, 6'h3f, 32'h100, 1);       // everything ignored in reset
        cyc(1, 0, 5'd9, 5'd16, 0, 0, 6'h2a, 0, 0);
        read_all;                                                          // rst low now: reset values and registers
        cyc(0, 0, 0, 5'd9, 0, 0, 6'h15, 0, 0);
        read_all;

        // ---- register writes (each writable register, then reads) ----
        wr(5'd12, 32'hA5A5A5A5, 5'd12); read_all;
        wr(5'd14, 32'h12345678, 5'd14); read_all;
        wr(5'd13, 32'hffffffff, 5'd13); read_all;                          // only the writable cause bits change
        wr(5'd13, 32'h00000000, 5'd13); read_all;
        wr(5'd13, 32'h00000100, 5'd13); wr(5'd13, 32'h00000200, 5'd13); wr(5'd13, 32'h00000300, 5'd13);
        wr(5'd13, 32'h00000400, 5'd13); wr(5'd13, 32'h0000f800, 5'd13); wr(5'd13, 32'hffff0000, 5'd13);
        wr(5'd13, 32'h0000007c, 5'd13); wr(5'd13, 32'h80000000, 5'd13);
        wr(5'd11, 32'h0, 5'd11);
        wr(5'd11, 32'hffffffff, 5'd11);
        wr(5'd9, 32'hdeadbeef, 5'd9); rd(5'd9); rd(5'd9);
        wr(5'd15, 32'hffffffff, 5'd15);                                   // PrId read-only
        wr(5'd16, 32'hffffffff, 5'd16);                                   // Config read-only
        for (i = 0; i < 32; i = i + 1)                                    // writes to every other register number: no effect
            if (i != 9 && i != 11 && i != 12 && i != 13 && i != 14) begin
                wr(i[4:0], 32'hffffffff, 5'd12);
                wr(i[4:0], 32'h0, 5'd14);
            end
        read_all;
        // we_i low: no write for any address
        for (i = 0; i < 32; i = i + 1)
            cyc(0, 0, i[4:0], i[4:0], 32'hcafef00d ^ i, 32'h0, int_i, 32'h0, 0);
        read_all;

        // ---- interrupt pins -> cause[15:10] one cycle later ----
        for (i = 0; i < 64; i = i + 1) cyc(0, 0, 5'd0, 5'd13, 32'h0, 32'h0, i[5:0], 32'h0, 0);
        for (i = 0; i < 20; i = i + 1) cyc(0, 0, 5'd0, 5'd13, 32'h0, 32'h0, $random(seed), 32'h0, 0);
        // writes to cause do not disturb IP bits
        for (i = 0; i < 8; i = i + 1) cyc(0, 1, 5'd13, 5'd13, $random(seed), 32'h0, $random(seed), 32'h0, 0);

        // ---- count wrap ----
        wr(5'd9, 32'hfffffffd, 5'd9); for (i = 0; i < 6; i = i + 1) rd(5'd9);
        wr(5'd9, 32'h7ffffffe, 5'd9); for (i = 0; i < 4; i = i + 1) rd(5'd9);
        // write COUNT on consecutive cycles
        wr(5'd9, 32'h100, 5'd9); wr(5'd9, 32'h200, 5'd9); wr(5'd9, 32'h300, 5'd9); rd(5'd9); rd(5'd9);

        // ---- timer interrupt ----
        for (d0 = 1; d0 <= 8; d0 = d0 + 1) begin
            wr(5'd11, 32'h0, 5'd11);                                       // compare 0, clear
            wr(5'd9, 32'h1000, 5'd9);                                      // count = 0x1000
            wr(5'd11, 32'h1000 + d0 + 1, 5'd11);
            for (i = 0; i < d0 + 6; i = i + 1) rd(5'd9);
            rd(5'd11);
            wr(5'd11, 32'h1000 + d0 + 1, 5'd11);                           // compare write de-asserts; count already past it
            for (i = 0; i < 4; i = i + 1) rd(5'd11);
        end
        // compare == 0 never triggers (count passes 0)
        wr(5'd11, 32'h0, 5'd11);
        wr(5'd9, 32'hfffffffd, 5'd9);
        for (i = 0; i < 8; i = i + 1) rd(5'd9);
        // compare write at the very edge where count==compare: de-assert wins
        wr(5'd11, 32'h0, 5'd11);
        wr(5'd9, 32'h50, 5'd9);
        wr(5'd11, 32'h55, 5'd11);
        for (i = 0; i < 3; i = i + 1) rd(5'd9);                            // count: 0x52..; compare at 0x55
        wr(5'd11, 32'h77, 5'd11);                                          // ... write another compare before the match
        for (i = 0; i < 40; i = i + 1) rd(5'd11);
        wr(5'd11, 32'h200, 5'd11);
        wr(5'd9, 32'h1fe, 5'd9);
        rd(5'd9);
        wr(5'd11, 32'h300, 5'd11);                                         // count==0x200 at this edge, compare 0x200: set and cleared
        for (i = 0; i < 4; i = i + 1) rd(5'd11);
        // timer interrupt stays asserted until compare is written
        wr(5'd11, 32'h3000, 5'd11);
        wr(5'd9, 32'h2fff, 5'd9);
        for (i = 0; i < 6; i = i + 1) rd(5'd9);
        wr(5'd9, 32'h0, 5'd9);                                             // still asserted
        for (i = 0; i < 5; i = i + 1) rd(5'd9);
        wr(5'd11, 32'h3000, 5'd11);
        for (i = 0; i < 5; i = i + 1) rd(5'd9);
        // reset clears it
        wr(5'd11, 32'h1, 5'd11);
        wr(5'd9, 32'h0, 5'd9);
        for (i = 0; i < 4; i = i + 1) rd(5'd11);
        cyc(1, 0, 0, 5'd11, 0, 0, 0, 0, 0);
        read_all;

        // ---- exceptions ----
        // start from known status: EXL=0
        wr(5'd12, 32'h10000000, 5'd12);
        for (i = 0; i < 2; i = i + 1)                                      // delay slot flag
            for (j = 0; j < 5; j = j + 1) begin
                case (j) 0: ex = 32'h8; 1: ex = 32'ha; 2: ex = 32'hc; 3: ex = 32'hd; default: ex = 32'h1; endcase
                wr(5'd12, 32'h10000000, 5'd12);                            // EXL = 0
                exc(ex, 32'h1000 + 32'h10 * j, i[0], 5'd14);               // first exception with EXL=0
                rd(5'd12); rd(5'd13); rd(5'd14);
                exc(ex, 32'h2000 + 32'h10 * j, ~i[0], 5'd14);              // second one with EXL=1: epc/BD unchanged except for 0x1
                rd(5'd12); rd(5'd13); rd(5'd14);
                exc(32'he, 32'h3000, i[0], 5'd12);                         // ERET clears EXL
                rd(5'd12); rd(5'd13); rd(5'd14);
            end
        // every handled type, every EXL/ds, various previous cause code / BD
        for (i = 0; i < 6; i = i + 1)
            for (j = 0; j < 4; j = j + 1) begin
                case (i) 0: ex = 32'h1; 1: ex = 32'h8; 2: ex = 32'ha; 3: ex = 32'hc; 4: ex = 32'hd; default: ex = 32'he; endcase
                wr(5'd12, (({$random(seed)} | 32'h10000000) & ~32'h2) | (j[0] ? 32'h2 : 32'h0), 5'd12);
                wr(5'd14, $random(seed), 5'd14);
                exc(ex, (j[1] ? 32'h00000002 : $random(seed)), j[1], 5'd13);
                rd(5'd12); rd(5'd13); rd(5'd14);
            end
        // exception values that must change nothing
        wr(5'd12, 32'h10000000, 5'd12);
        for (i = 0; i < 40; i = i + 1) begin
            case (i)
                0: ex = 32'h2;  1: ex = 32'h3;  2: ex = 32'h4;  3: ex = 32'h5;  4: ex = 32'h6;  5: ex = 32'h7;
                6: ex = 32'h9;  7: ex = 32'hb;  8: ex = 32'hf;  9: ex = 32'h10; 10: ex = 32'h80000001; 11: ex = 32'h00000108;
                12: ex = 32'hffffffff; 13: ex = 32'h0000010e; 14: ex = 32'h80000000;
                default: ex = (32'h1 << (i - 15)) | 32'h100;
            endcase
            exc(ex, 32'h4000 + i, i[0], 5'd13);
            rd(5'd12); rd(5'd14);
        end
        // exception with EXL=0 then writes in later cycles
        wr(5'd12, 32'h10000000, 5'd12);
        exc(32'h8, 32'hABCD0, 0, 5'd14);
        wr(5'd14, 32'h55555555, 5'd14);
        wr(5'd12, 32'h10000000, 5'd12);
        exc(32'hc, 32'h0, 1, 5'd14);                                       // epc = 0 - 4 = 0xfffffffc
        exc(32'he, 32'h0, 0, 5'd12);
        exc(32'h1, 32'h3, 1, 5'd14);

        // ---- reset during activity ----
        cyc(1, 1, 5'd14, 5'd14, 32'hffffffff, 32'h8, 6'h3f, 32'h444, 1);
        read_all;

        // ---- random ----
        rst_left = 0;
        for (n = 0; n < 60000; n = n + 1) begin
            ex = pick_exc(0);
            we = (($unsigned($random(seed)) % 100) < 35);
            k = $unsigned($random(seed)) % 100;
            if (k < 60) begin
                case ($unsigned($random(seed)) % 5)
                    0: wa = 5'd9;  1: wa = 5'd11; 2: wa = 5'd12; 3: wa = 5'd13; default: wa = 5'd14;
                endcase
            end else if (k < 70) wa = 5'd15 + ($random(seed) & 1);
            else wa = $random(seed);
            dd = rnd_special(0);
            // make timer events frequent: aim COUNT/COMPARE near each other (ref values are read at P+3, open loop for the dut)
            if (we && wa == 5'd9 && ($unsigned($random(seed)) % 4 == 0) && compare_o_r != 0) dd = compare_o_r - 1 - ($unsigned($random(seed)) % 4);
            if (we && wa == 5'd11 && ($unsigned($random(seed)) % 3 != 0)) dd = count_o_r + 2 + ($unsigned($random(seed)) % 6);
            // do not write COUNT at the edge where count==compare!=0 (comparison against the written value is unspecified)
            if (we && wa == 5'd9 && compare_o_r != 32'h0 && count_o_r == compare_o_r) we = 0;
            // no write to STATUS/CAUSE/EPC at an edge with a handled exception (precedence unspecified)
            if (handled_exc(ex) && we && (wa == 5'd12 || wa == 5'd13 || wa == 5'd14)) we = 0;
            ra = ($unsigned($random(seed)) % 4 == 0) ? ($random(seed)) : (5'd9 + ($unsigned($random(seed)) % 8));
            ia = ($unsigned($random(seed)) % 8 == 0) ? ($unsigned($random(seed)) % 8) : $random(seed);
            ds = $random(seed);
            // occasional (synchronous) reset of 1..3 cycles, rst only changes at P+3
            if (rst_left > 0) begin r = 1; rst_left = rst_left - 1; end
            else if ($unsigned($random(seed)) % 150 == 0) begin r = 1; rst_left = $unsigned($random(seed)) % 3; end
            else r = 0;
            if (handled_exc(ex) && !r) nexc = nexc + 1;
            cyc(r, we, wa, ra, dd, ex, $random(seed), ia, ds);
        end
        rd(5'd9); read_all;
        $finish;
    end

    final begin
        $display("Hint: mismatches data=%0d count=%0d compare=%0d status=%0d cause=%0d epc=%0d config=%0d prid=%0d timer_int=%0d (timer_int high in %0d samples)",
                 e_data, e_count, e_cmp, e_stat, e_cause, e_epc, e_cfg, e_prid, e_tint, ntimer);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
