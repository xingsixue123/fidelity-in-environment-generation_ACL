`timescale 1ns/1ps

// Testbench for the CP0 register file.
//  * clk rising edges at 5,15,25.. ns; stimulus applied 1 ns after a rising edge (all inputs are first driven at 1 ns).
//  * all outputs compared at +0.5, +2, +5.5, +9.5 ns after every rising edge (reference X bits match anything).
//  * reset only at start-up (raddr is swept over all addresses while rst is high: data_o must be 0).
//  * never stimulated: writes to CAUSE, a register write together with an exception/ERET in the same cycle,
//    a COUNT/COMPARE write on the very edge where the timer match is evaluated, int_i != 0, raddr outside
//    {9,11..16} other than address 0 right after reset.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst;
    reg         we_i;
    reg  [4:0]  waddr_i, raddr_i;
    reg  [31:0] data_i, excepttype_i, current_inst_addr_i;
    reg  [5:0]  int_i;
    reg         is_in_delayslot_i;

    wire [31:0] data_ref, count_ref, compare_ref, status_ref, cause_ref, epc_ref, config_ref, prid_ref;
    wire        timer_ref;
    wire [31:0] data_dut, count_dut, compare_dut, status_dut, cause_dut, epc_dut, config_dut, prid_dut;
    wire        timer_dut;

    RefModule ref_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                     .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                     .is_in_delayslot_i(is_in_delayslot_i),
                     .data_o(data_ref), .count_o(count_ref), .compare_o(compare_ref), .status_o(status_ref),
                     .cause_o(cause_ref), .epc_o(epc_ref), .config_o(config_ref), .prid_o(prid_ref),
                     .timer_int_o(timer_ref));
    TopModule dut_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                     .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                     .is_in_delayslot_i(is_in_delayslot_i),
                     .data_o(data_dut), .count_o(count_dut), .compare_o(compare_dut), .status_o(status_dut),
                     .cause_o(cause_dut), .epc_o(epc_dut), .config_o(config_dut), .prid_o(prid_dut),
                     .timer_int_o(timer_dut));

    integer errors = 0, samples = 0;
    integer e_data = 0, e_count = 0, e_compare = 0, e_status = 0, e_cause = 0, e_epc = 0, e_config = 0, e_prid = 0, e_timer = 0;

    function automatic bit bad_bits(input logic [255:0] r, input logic [255:0] d, input int w);
        logic [255:0] m;
        m = (256'd1 << w) - 256'd1;
        if ((^(r & m)) !== 1'bx) begin
            bad_bits = (((r ^ d) & m) !== 256'd0);         // fast path: no X in the reference
        end else begin
            bad_bits = 1'b0;
            for (int i = 0; i < w; i++)
                if (r[i] !== 1'bx && r[i] !== d[i]) bad_bits = 1'b1;
        end
    endfunction

    task automatic check;
        bit e;
        e = 1'b0;
        if (bad_bits(data_ref,    data_dut,    32)) begin e = 1'b1; e_data++;    end
        if (bad_bits(count_ref,   count_dut,   32)) begin e = 1'b1; e_count++;   end
        if (bad_bits(compare_ref, compare_dut, 32)) begin e = 1'b1; e_compare++; end
        if (bad_bits(status_ref,  status_dut,  32)) begin e = 1'b1; e_status++;  end
        if (bad_bits(cause_ref,   cause_dut,   32)) begin e = 1'b1; e_cause++;   end
        if (bad_bits(epc_ref,     epc_dut,     32)) begin e = 1'b1; e_epc++;     end
        if (bad_bits(config_ref,  config_dut,  32)) begin e = 1'b1; e_config++;  end
        if (bad_bits(prid_ref,    prid_dut,    32)) begin e = 1'b1; e_prid++;    end
        if (bad_bits(timer_ref,   timer_dut,   1))  begin e = 1'b1; e_timer++;   end
        samples++;
        if (e) errors++;
    endtask

    always @(posedge clk) begin
        #0.5 check();
        #1.5 check();
        #3.5 check();
        #4.0 check();
    end

    // ---------------------------------------------------------------- stimulus helpers
    // one clock cycle with all inputs given
    task automatic cy(input we, input [4:0] wa, input [31:0] d, input [31:0] exc, input [4:0] ra,
                      input [31:0] cur, input ds);
        we_i = we; waddr_i = wa; data_i = d; excepttype_i = exc; raddr_i = ra;
        current_inst_addr_i = cur; is_in_delayslot_i = ds;
        @(posedge clk); #1;
    endtask

    // inert cycle (random don't-care values on the unused inputs)
    task automatic idle_c(input [4:0] ra);
        cy(1'b0, $urandom, $urandom, 32'd0, ra, $urandom, $urandom);
    endtask

    task automatic idle_n(input int n, input [4:0] ra);
        repeat (n) idle_c(ra);
    endtask

    function automatic [4:0] lreg(input int k);   // listed read addresses
        case (k % 7)
            0: lreg = 5'd9;
            1: lreg = 5'd11;
            2: lreg = 5'd12;
            3: lreg = 5'd13;
            4: lreg = 5'd14;
            5: lreg = 5'd15;
            default: lreg = 5'd16;
        endcase
    endfunction

    // read all listed registers, one per cycle
    task automatic read_all;
        for (int k = 0; k < 7; k++) idle_c(lreg(k));
    endtask

    // register write (never CAUSE); moves a COUNT/COMPARE write away from the timer-match edge
    task automatic wr(input [4:0] wa, input [31:0] d, input [4:0] ra);
        if ((wa == 5'd9 || wa == 5'd11) && compare_ref !== 32'd0 && count_ref === compare_ref) idle_c(ra);
        cy(1'b1, wa, d, 32'd0, ra, $urandom, $urandom);
    endtask

    // exception / ERET cycle (no register write in the same cycle)
    task automatic ex(input [31:0] t, input [31:0] cur, input ds, input [4:0] ra);
        cy(1'b0, $urandom, $urandom, t, ra, cur, ds);
    endtask

    function automatic [31:0] ex_type(input int k);
        case (k % 5)
            0: ex_type = 32'h00000001;
            1: ex_type = 32'h00000008;
            2: ex_type = 32'h0000000a;
            3: ex_type = 32'h0000000c;
            default: ex_type = 32'h0000000d;
        endcase
    endfunction

    function automatic [31:0] ex_other(input int k);   // values that must change nothing
        case (k % 14)
            0: ex_other = 32'h00000002;
            1: ex_other = 32'h00000003;
            2: ex_other = 32'h00000004;
            3: ex_other = 32'h00000005;
            4: ex_other = 32'h00000006;
            5: ex_other = 32'h00000007;
            6: ex_other = 32'h00000009;
            7: ex_other = 32'h0000000b;
            8: ex_other = 32'h0000000f;
            9: ex_other = 32'h00000010;
            10: ex_other = 32'h00000018;
            11: ex_other = 32'h00000100;
            12: ex_other = 32'h80000001;
            default: ex_other = 32'hFFFFFFFF;
        endcase
    endfunction

    function automatic [31:0] rnd_addr();
        case ($urandom % 5)
            0: rnd_addr = $urandom % 8;
            1: rnd_addr = 32'hFFFFFFFC + ($urandom % 8);
            2: rnd_addr = {$urandom} & 32'h0000FFFF;
            default: rnd_addr = $urandom;
        endcase
    endfunction

    // ---------------------------------------------------------------- stimulus
    integer i, j, k, t, bd, exl, ds, v;
    reg [31:0] cur, cmp;

    initial begin
        // everything is first driven at 1 ns (after every always-block is waiting)
        #1;
        rst = 1'b1; we_i = 1'b0; waddr_i = 5'd0; raddr_i = 5'd0; data_i = 32'd0; excepttype_i = 32'd0;
        int_i = 6'd0; current_inst_addr_i = 32'd0; is_in_delayslot_i = 1'b0;
        // ---- reset: data_o is 0 for every address while rst is high
        @(posedge clk); #1;
        for (i = 0; i < 32; i = i + 1) begin
            raddr_i = i;
            @(posedge clk); #1;
        end
        raddr_i = 5'd9; #3; raddr_i = 5'd12; #3; raddr_i = 5'd0;
        @(posedge clk); #1;
        rst = 1'b0;                       // released right after an edge, raddr = 0 (unlisted address)
        idle_n(2, 5'd0);

        // ---- reset values, counting
        for (i = 0; i < 3; i = i + 1) read_all;

        // ---- plain register writes and read back
        wr(5'd12, 32'hFFFFFFFD, 5'd12); idle_n(2, 5'd12);
        wr(5'd12, 32'h00000000, 5'd12); idle_n(2, 5'd12);
        wr(5'd12, 32'h10000000, 5'd12); idle_n(2, 5'd12);
        wr(5'd12, 32'hA5A55A5A, 5'd12); idle_n(2, 5'd12);
        wr(5'd14, 32'h89ABCDEF, 5'd14); idle_n(2, 5'd14);
        wr(5'd14, 32'h00000000, 5'd14); idle_n(2, 5'd14);
        wr(5'd14, 32'hFFFFFFFF, 5'd14); idle_n(2, 5'd14);
        wr(5'd11, 32'h12345678, 5'd11); idle_n(2, 5'd11);
        wr(5'd11, 32'h00000000, 5'd11); idle_n(2, 5'd11);
        wr(5'd9,  32'h00000100, 5'd9);  idle_n(3, 5'd9);
        wr(5'd9,  32'hFFFFFFFC, 5'd9);  idle_n(8, 5'd9);          // count wraps through 0 (compare is 0: no timer interrupt)
        // writes to registers that are not writable / unlisted must change nothing
        for (i = 0; i < 32; i = i + 1)
            if (i != 9 && i != 11 && i != 12 && i != 13 && i != 14) begin
                cy(1'b1, i, 32'hC3C3C3C3 ^ i, 32'd0, lreg(i), $urandom, $urandom);
                read_all;
            end
        // we_i = 0 with every write address must change nothing
        for (i = 0; i < 32; i = i + 1) begin
            cy(1'b0, i, 32'hDEADBEEF, 32'd0, lreg(i), $urandom, $urandom);
        end
        read_all;
        wr(5'd12, 32'h10000000, 5'd12);

        // ---- timer interrupt
        for (k = 0; k <= 9; k = k + 1) begin
            wr(5'd11, count_ref + k, 5'd11);
            for (j = 0; j < 14; j = j + 1) idle_c(lreg(j));
            wr(5'd11, 32'd0, 5'd11);                 // COMPARE write clears timer_int_o
            idle_n(2, 5'd11);
        end
        // compare behind the count: no match until the count is rewritten
        wr(5'd9, 32'd1000, 5'd9);
        wr(5'd11, 32'd999, 5'd11);
        idle_n(20, 5'd9);
        for (k = 0; k < 6; k = k + 1) begin
            wr(5'd9, 32'd999 - k, 5'd9);             // count written to just below / at compare
            for (j = 0; j < 10; j = j + 1) idle_c(lreg(j));
            wr(5'd11, 32'd999, 5'd11);               // re-arm (clears)
            idle_n(1, 5'd11);
        end
        wr(5'd9, 32'd1000, 5'd9); idle_n(4, 5'd9);
        // compare = 1, count = 0
        wr(5'd11, 32'd1, 5'd11); wr(5'd9, 32'd0, 5'd9); idle_n(6, 5'd9);
        wr(5'd11, 32'd1, 5'd11); idle_n(3, 5'd11);                // clears; count far from 1
        // compare 0 with count wrapping through 0 (no interrupt) twice
        wr(5'd11, 32'd0, 5'd11);
        wr(5'd9, 32'hFFFFFFFE, 5'd9); idle_n(8, 5'd9);
        wr(5'd9, 32'hFFFFFFFF, 5'd9); idle_n(8, 5'd9);
        // compare = 0xFFFFFFFF reached by wrapping count
        wr(5'd11, 32'hFFFFFFFF, 5'd11);
        wr(5'd9, 32'hFFFFFFF9, 5'd9); idle_n(12, 5'd9);
        wr(5'd11, 32'd0, 5'd11); idle_n(2, 5'd11);
        // timer interrupt stays high (sticky) while other registers are written, count keeps running
        wr(5'd11, count_ref + 4, 5'd11); idle_n(8, 5'd9);
        wr(5'd12, 32'h12345678, 5'd12); wr(5'd14, 32'h55555555, 5'd14); idle_n(6, 5'd11);
        wr(5'd9, 32'd0, 5'd9); idle_n(4, 5'd9);
        wr(5'd11, count_ref + 3, 5'd11);                          // clear and re-arm in one write
        idle_n(8, 5'd11);
        wr(5'd11, 32'd0, 5'd11); idle_n(2, 5'd11);
        wr(5'd12, 32'h10000000, 5'd12);

        // ---- exceptions: type x EXL(before) x BD(before) x delay slot, EXL prepared by ERET (A) or STATUS write (B)
        for (v = 0; v < 2; v = v + 1)
            for (t = 0; t < 5; t = t + 1)
                for (exl = 0; exl < 2; exl = exl + 1)
                    for (bd = 0; bd < 2; bd = bd + 1)
                        for (ds = 0; ds < 2; ds = ds + 1) begin
                            cur = 32'h00400000 + 32'h100 * (t + 5 * ds) + 32'h8 * exl + bd;
                            // prepare BD
                            ex(32'h00000001, 32'h7777_0000 + bd, bd, 5'd13);
                            if (v == 0) begin
                                if (exl == 0) ex(32'h0000000e, $urandom, $urandom, 5'd12);
                                else          idle_c(5'd12);
                            end else begin
                                wr(5'd12, ($urandom & 32'hFFFFFFFD) | {30'd0, exl[0], 1'b0}, 5'd12);
                            end
                            wr(5'd14, 32'hDEAD0000 + 32'h10 * t + ds, 5'd14);
                            ex(ex_type(t), cur, ds[0], 5'd13);
                            idle_c(5'd13); idle_c(5'd14); idle_c(5'd12);
                            // second exception directly after (EXL is now 1)
                            ex(ex_type(t + 1 + bd), cur ^ 32'h0000FF00, ~ds[0], 5'd14);
                            idle_c(5'd13); idle_c(5'd14);
                            ex(ex_type(t + 3), 32'd2, ds[0], 5'd13);       // small address, wraps with ds (EXL=1: only for 0x1)
                            idle_c(5'd14);
                            ex(32'h00000001, 32'd1 + ds, ds[0], 5'd14);    // interrupt: always loads EPC/BD
                            idle_c(5'd13); idle_c(5'd12);
                            // ERET
                            ex(32'h0000000e, $urandom, $urandom, 5'd12);
                            idle_c(5'd12); idle_c(5'd13);
                        end
        // ERET with EXL already 0, with other status bits set
        wr(5'd12, 32'hFFFFFFFD, 5'd12); ex(32'h0000000e, 32'd5, 1'b0, 5'd12); idle_n(2, 5'd12);
        wr(5'd12, 32'hFFFFFFFF, 5'd12); ex(32'h0000000e, 32'd5, 1'b1, 5'd12); idle_n(2, 5'd12);
        wr(5'd12, 32'h00000000, 5'd12); ex(32'h0000000e, 32'd5, 1'b0, 5'd12); idle_n(2, 5'd12);
        // other excepttype values change nothing (EXL 0 and 1, BD 0 and 1)
        for (exl = 0; exl < 2; exl = exl + 1)
            for (bd = 0; bd < 2; bd = bd + 1)
                for (k = 0; k < 14; k = k + 1) begin
                    ex(32'h00000001, 32'h1111_0000, bd, 5'd13);
                    if (exl == 0) ex(32'h0000000e, 32'd0, 1'b0, 5'd12);
                    wr(5'd14, 32'hCAFE0000, 5'd14);
                    ex(ex_other(k), 32'h2222_2222, ~bd[0], 5'd13);
                    idle_c(5'd14); idle_c(5'd12); idle_c(5'd13);
                end
        // exception address corner cases
        for (k = 0; k < 8; k = k + 1) begin
            ex(32'h0000000e, 32'd0, 1'b0, 5'd12);
            ex(ex_type(k), k, 1'b1, 5'd14);
            idle_c(5'd13);
            ex(32'h0000000e, 32'd0, 1'b0, 5'd12);
            ex(ex_type(k), 32'hFFFFFFFC + k, 1'b0, 5'd14);
            idle_c(5'd13);
            ex(32'h0000000e, 32'd0, 1'b0, 5'd12);
            ex(ex_type(k), 32'h80000000 + k, 1'b1, 5'd14);
            idle_c(5'd13);
        end
        wr(5'd12, 32'h10000000, 5'd12);

        // ---- random section
        for (i = 0; i < 25000; i = i + 1) begin
            k = $urandom % 100;
            if (k < 45) begin                                         // idle
                idle_c(lreg($urandom));
            end else if (k < 60) begin                                // write status / epc / unlisted address
                case ($urandom % 6)
                    0, 1: wr(5'd12, $urandom, lreg($urandom));
                    2, 3: wr(5'd14, $urandom, lreg($urandom));
                    4:    wr(5'd12, ($urandom & 32'hFFFFFFFD) | (($urandom % 2) << 1), lreg($urandom));
                    default: begin
                        v = $urandom % 32;
                        if (v == 9 || v == 11 || v == 12 || v == 13 || v == 14) v = 10;
                        cy(1'b1, v, $urandom, 32'd0, lreg($urandom), $urandom, $urandom);
                    end
                endcase
            end else if (k < 68) begin                                // COUNT / COMPARE writes
                case ($urandom % 8)
                    0: wr(5'd9, $urandom, lreg($urandom));
                    1: wr(5'd9, 32'hFFFFFFF8 + ($urandom % 8), lreg($urandom));
                    2: wr(5'd9, compare_ref - 1 - ($urandom % 6), lreg($urandom));
                    3: wr(5'd11, count_ref + 2 + ($urandom % 9), lreg($urandom));
                    4: wr(5'd11, count_ref + 1, lreg($urandom));
                    5: wr(5'd11, $urandom, lreg($urandom));
                    6: wr(5'd11, 32'd0, lreg($urandom));
                    default: wr(5'd9, 32'd0, lreg($urandom));
                endcase
            end else begin                                            // exceptions / ERET
                case ($urandom % 10)
                    0, 1, 2, 3, 4, 5: ex(ex_type($urandom), rnd_addr(), $urandom, lreg($urandom));
                    6, 7:             ex(32'h0000000e, $urandom, $urandom, lreg($urandom));
                    default:          ex(ex_other($urandom), $urandom, $urandom, lreg($urandom));
                endcase
            end
        end
        read_all;
        idle_n(3, 5'd12);
        $finish;
    end

    final begin
        if (e_data)    $display("Hint: Output 'data_o' has %0d mismatching samples.", e_data);
        if (e_count)   $display("Hint: Output 'count_o' has %0d mismatching samples.", e_count);
        if (e_compare) $display("Hint: Output 'compare_o' has %0d mismatching samples.", e_compare);
        if (e_status)  $display("Hint: Output 'status_o' has %0d mismatching samples.", e_status);
        if (e_cause)   $display("Hint: Output 'cause_o' has %0d mismatching samples.", e_cause);
        if (e_epc)     $display("Hint: Output 'epc_o' has %0d mismatching samples.", e_epc);
        if (e_config)  $display("Hint: Output 'config_o' has %0d mismatching samples.", e_config);
        if (e_prid)    $display("Hint: Output 'prid_o' has %0d mismatching samples.", e_prid);
        if (e_timer)   $display("Hint: Output 'timer_int_o' has %0d mismatching samples.", e_timer);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
