`timescale 1ns/1ps
// Testbench: CP0 register file.
// Every cycle all 9 outputs are compared (10 samples per clock cycle).
// Masks / avoided stimulus (prompt silent or ambiguous):
//   * the registers are not compared from an rst change until the next clock edge (neutral to sync/async reset);
//     data_o IS compared there (it must be 0 combinationally while rst is high),
//   * data_o is not compared for raddr_i outside {9,11,12,13,14,15,16},
//   * no write to STATUS/EPC in a cycle where the exception of that cycle also writes them, and no COUNT/COMPARE
//     write in a cycle where count_o == compare_o != 0 (priority between simultaneous updates is not specified),
//   * rst is held for at least one clock edge.
// CAUSE: only bits 9:8, 23, 22 are writable (as in the usual CP0), checked with random write data.
module tb;
    reg         clk = 0;
    always #5 clk = ~clk;

    reg         rst, we_i, is_in_delayslot_i;
    reg  [4:0]  waddr_i, raddr_i;
    reg  [31:0] data_i, excepttype_i, current_inst_addr_i;
    reg  [5:0]  int_i;

    wire [31:0] r_data, r_count, r_compare, r_status, r_cause, r_epc, r_config, r_prid;
    wire        r_timer;
    wire [31:0] d_data, d_count, d_compare, d_status, d_cause, d_epc, d_config, d_prid;
    wire        d_timer;

    RefModule ref_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                     .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                     .is_in_delayslot_i(is_in_delayslot_i), .data_o(r_data), .count_o(r_count), .compare_o(r_compare),
                     .status_o(r_status), .cause_o(r_cause), .epc_o(r_epc), .config_o(r_config), .prid_o(r_prid),
                     .timer_int_o(r_timer));
    TopModule dut_i (.clk(clk), .rst(rst), .we_i(we_i), .waddr_i(waddr_i), .raddr_i(raddr_i), .data_i(data_i),
                     .excepttype_i(excepttype_i), .int_i(int_i), .current_inst_addr_i(current_inst_addr_i),
                     .is_in_delayslot_i(is_in_delayslot_i), .data_o(d_data), .count_o(d_count), .compare_o(d_compare),
                     .status_o(d_status), .cause_o(d_cause), .epc_o(d_epc), .config_o(d_config), .prid_o(d_prid),
                     .timer_int_o(d_timer));

    wire raddr_ok = (raddr_i == 5'd9) || (raddr_i == 5'd11) || (raddr_i == 5'd12) || (raddr_i == 5'd13) ||
                    (raddr_i == 5'd14) || (raddr_i == 5'd15) || (raddr_i == 5'd16);

    integer errors = 0, samples = 0;
    reg chk = 0, mask = 0;
    integer n_timer = 0;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk) begin
                samples = samples + 1;
                if ((!mask && {r_count, r_compare, r_status, r_cause, r_epc, r_config, r_prid, r_timer} !==
                              {d_count, d_compare, d_status, d_cause, d_epc, d_config, d_prid, d_timer}) ||
                    ((raddr_ok || rst) && r_data !== d_data)) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t rst=%b we=%b waddr=%0d raddr=%0d exc=%h | exp data=%h cnt=%h cmp=%h st=%h ca=%h epc=%h cfg=%h pr=%h ti=%b | got data=%h cnt=%h cmp=%h st=%h ca=%h epc=%h cfg=%h pr=%h ti=%b",
                                 $time, rst, we_i, waddr_i, raddr_i, excepttype_i,
                                 r_data, r_count, r_compare, r_status, r_cause, r_epc, r_config, r_prid, r_timer,
                                 d_data, d_count, d_compare, d_status, d_cause, d_epc, d_config, d_prid, d_timer);
                end
            end
        end
    end
    always @(posedge clk) if (chk && r_timer === 1'b1) n_timer = n_timer + 1;

    task cyc;
        begin
            @(posedge clk); #0.2; mask = 0; #1.8;
        end
    endtask

    task set_rst(input v);
        begin
            if (v !== rst) mask = 1;
            rst = v;
        end
    endtask

    // does the exception of this cycle write STATUS / EPC ?   (uses the reference's current registers = pre-edge state)
    function exc_writes_status(input [31:0] e);
        exc_writes_status = (e == 32'h1 || e == 32'h8 || e == 32'ha || e == 32'hc || e == 32'hd || e == 32'he);
    endfunction
    function exc_writes_epc(input [31:0] e);
        exc_writes_epc = (e == 32'h1) || ((e == 32'h8 || e == 32'ha || e == 32'hc || e == 32'hd) && r_status[1] == 1'b0);
    endfunction

    // apply one cycle of stimulus (after conflict filtering) and wait for the edge
    task drive(input r, input w, input [4:0] wa, input [4:0] ra, input [31:0] d, input [31:0] ex,
               input [5:0] it, input [31:0] ca, input ds);
        reg w2;
        begin
            w2 = w;
            if (w2 && wa == 5'd12 && exc_writes_status(ex)) w2 = 0;
            if (w2 && wa == 5'd14 && exc_writes_epc(ex))    w2 = 0;
            if (w2 && (wa == 5'd9 || wa == 5'd11) && r_compare != 32'd0 && r_count == r_compare) w2 = 0;
            set_rst(r);
            we_i = w2; waddr_i = wa; raddr_i = ra; data_i = d; excepttype_i = ex; int_i = it;
            current_inst_addr_i = ca; is_in_delayslot_i = ds;
            cyc;
        end
    endtask

    task idle_cycle;
        begin drive(0, 0, 0, 5'd9, 0, 0, 0, 0, 0); end
    endtask
    task wr(input [4:0] a, input [31:0] d);
        begin drive(0, 1, a, a, d, 0, 0, 0, 0); end
    endtask
    task exc(input [31:0] e, input [31:0] ca, input ds);
        begin drive(0, 0, 0, 5'd13, 0, e, 0, ca, ds); end
    endtask
    task read_all;
        integer k;
        begin
            for (k = 9; k <= 16; k = k + 1) drive(0, 0, 0, k[4:0], 0, 0, 0, 0, 0);
        end
    endtask

    function [31:0] rdata(input integer kind);
        reg [31:0] x;
        begin
            x = $urandom;
            case (kind % 8)
                0: rdata = x;
                1: rdata = x & 32'hF;
                2: rdata = 32'h0;
                3: rdata = 32'hFFFF_FFFF;
                4: rdata = x | 32'h0000_0003;
                5: rdata = x & 32'hFFFF_FFFC;
                6: rdata = 32'h0000_0001 << $urandom_range(0, 31);
                default: rdata = x;
            endcase
        end
    endfunction

    function [4:0] rwaddr(input integer dummy);
        begin
            case ($urandom_range(0, 9))
                0: rwaddr = 5'd9;
                1: rwaddr = 5'd9;
                2: rwaddr = 5'd11;
                3: rwaddr = 5'd12;
                4: rwaddr = 5'd12;
                5: rwaddr = 5'd13;
                6: rwaddr = 5'd13;
                7: rwaddr = 5'd14;
                8: rwaddr = $urandom_range(15, 16);
                default: rwaddr = $urandom;
            endcase
        end
    endfunction
    function [4:0] rraddr(input integer dummy);
        begin
            case ($urandom_range(0, 9))
                0: rraddr = 5'd9;
                1: rraddr = 5'd11;
                2: rraddr = 5'd12;
                3: rraddr = 5'd13;
                4: rraddr = 5'd14;
                5: rraddr = 5'd15;
                6: rraddr = 5'd16;
                7: rraddr = $urandom_range(9, 16);
                8: rraddr = $urandom;
                default: rraddr = $urandom_range(12, 14);
            endcase
        end
    endfunction
    function [31:0] rexc(input integer pexc);
        reg [31:0] e;
        begin
            case ($urandom_range(0, 15))
                0, 1: e = 32'h1;
                2, 3: e = 32'h8;
                4:    e = 32'ha;
                5:    e = 32'hc;
                6:    e = 32'hd;
                7, 8: e = 32'he;
                9:    e = $urandom_range(0, 15);
                10:   e = $urandom;
                11:   e = 32'h0000_0100 | ($urandom_range(0, 15));
                12:   e = 32'h8000_0001;
                default: e = 32'h0;
            endcase
            rexc = ($urandom_range(0, 99) < pexc) ? e : 32'h0;
        end
    endfunction

    integer i, mode, pexc, k;
    reg w; reg [31:0] dd, ca;
    initial begin
        rst = 1; we_i = 0; waddr_i = 0; raddr_i = 9; data_i = 0; excepttype_i = 0; int_i = 0;
        current_inst_addr_i = 0; is_in_delayslot_i = 0;
        cyc; cyc; cyc;
        chk = 1;
        // ---- reset values
        drive(1, 0, 0, 5'd9, 0, 0, 0, 0, 0);
        for (k = 9; k <= 16; k = k + 1) drive(1, 0, 0, k[4:0], 0, 0, 0, 0, 0);       // data_o = 0 while rst
        drive(1, 1, 5'd12, 5'd12, 32'hFFFF_FFFF, 32'h1, 6'h3F, 32'h1000, 1);          // writes / exceptions ignored in reset
        drive(0, 0, 0, 5'd12, 0, 0, 0, 0, 0);
        read_all;
        // ---- counter increments, count write
        for (k = 0; k < 4; k = k + 1) idle_cycle;
        wr(5'd9, 32'h0000_00F0);
        for (k = 0; k < 3; k = k + 1) idle_cycle;
        wr(5'd9, 32'hFFFF_FFFD);                 // wraps through 0xFFFFFFFF -> 0
        for (k = 0; k < 6; k = k + 1) idle_cycle;
        // ---- timer interrupt
        wr(5'd11, 32'd8);                        // compare = 8, count is ~ 7+: timer fires within a few cycles
        for (k = 0; k < 4; k = k + 1) idle_cycle;
        wr(5'd9, 32'd3);
        for (k = 0; k < 8; k = k + 1) idle_cycle; // count passes 8 -> timer_int stays asserted
        wr(5'd11, 32'd100);                      // writing compare clears it
        for (k = 0; k < 4; k = k + 1) idle_cycle;
        wr(5'd9, 32'd97);
        for (k = 0; k < 6; k = k + 1) idle_cycle; // fires at count==100
        wr(5'd11, 32'd0);                         // compare 0 clears and disables
        wr(5'd9, 32'd0);
        for (k = 0; k < 4; k = k + 1) idle_cycle;
        wr(5'd9, 32'hFFFF_FFFC);
        wr(5'd11, 32'hFFFF_FFFF);                 // fires when count == 0xFFFFFFFF
        for (k = 0; k < 8; k = k + 1) idle_cycle;
        wr(5'd11, 32'd1);                         // compare = 1, count is small now, a hit may follow
        wr(5'd9, 32'd0);
        for (k = 0; k < 4; k = k + 1) idle_cycle;
        wr(5'd11, 32'd0);
        // ---- registers write
        wr(5'd12, 32'hFFFF_FFFF); read_all;
        wr(5'd12, 32'h0000_0000); read_all;
        wr(5'd12, 32'h1234_5678); read_all;
        wr(5'd14, 32'hCAFE_BABE); read_all;
        wr(5'd13, 32'hFFFF_FFFF); read_all;       // only [9:8],[23],[22] writable
        drive(0, 0, 0, 5'd13, 0, 0, 6'h2A, 0, 0); drive(0, 0, 0, 5'd13, 0, 0, 6'h15, 0, 0); drive(0, 0, 0, 5'd13, 0, 0, 6'h00, 0, 0);
        wr(5'd13, 32'h0000_0000); read_all;
        wr(5'd13, 32'h0000_0100); read_all;
        wr(5'd13, 32'h0080_0000); read_all;
        wr(5'd13, 32'h0040_0300); read_all;
        wr(5'd15, 32'hFFFF_FFFF); wr(5'd16, 32'hFFFF_FFFF); wr(5'd10, 32'hFFFF_FFFF); wr(5'd0, 32'hFFFF_FFFF); wr(5'd17, 32'hFFFF_FFFF); wr(5'd31, 32'hFFFF_FFFF);
        read_all;
        // ---- exceptions
        wr(5'd12, 32'h1000_0000); wr(5'd14, 32'h0); wr(5'd13, 32'h0);
        exc(32'h8, 32'h0000_1000, 0); read_all;            // EXL was 0: epc = addr, BD=0, ExcCode=8, EXL=1
        exc(32'ha, 32'h0000_2000, 1); read_all;            // EXL=1: epc/BD unchanged, ExcCode=10
        exc(32'hc, 32'h0000_3000, 1); read_all;
        exc(32'hd, 32'h0000_4000, 0); read_all;
        exc(32'h1, 32'h0000_5000, 1); read_all;            // interrupt ignores EXL: epc=addr-4, BD=1, code 0
        exc(32'h1, 32'h0000_6000, 0); read_all;            // BD cleared
        exc(32'he, 32'h0000_7000, 0); read_all;            // ERET clears EXL only
        exc(32'hc, 32'h0000_8000, 1); read_all;            // EXL=0 again: delay slot -> epc = addr-4, BD=1
        exc(32'he, 32'h0, 0);
        exc(32'h8, 32'h0000_0000, 1); read_all;            // addr-4 wraps
        exc(32'he, 32'h0, 0);
        exc(32'ha, 32'h0000_0002, 1); read_all;
        exc(32'he, 32'h0, 0);
        exc(32'hd, 32'hFFFF_FFFF, 0); read_all;
        // non-listed exception values change nothing
        exc(32'he, 32'h0, 0);
        for (k = 0; k < 40; k = k + 1) begin
            exc((k < 16) ? k : ($urandom | 32'h0000_0010), $urandom, $urandom);
            if (k == 1 || k == 8 || k == 10 || k == 12 || k == 13 || k == 14) exc(32'he, 32'h0, 0);
            if (k == 1 || k == 8 || k == 10 || k == 12 || k == 13) begin end
        end
        read_all;
        // interrupt inputs reach cause[15:10] one cycle later
        for (k = 0; k < 20; k = k + 1) drive(0, 0, 0, 5'd13, 0, 0, $urandom, 0, 0);
        // reset in the middle of everything
        drive(1, 0, 0, 5'd12, 0, 0, 6'h3F, 0, 0);
        drive(1, 0, 0, 5'd13, 0, 0, 6'h3F, 0, 0);
        drive(0, 0, 0, 5'd13, 0, 0, 6'h3F, 0, 0);
        read_all;
        // ---- random stress, several mixes
        for (mode = 0; mode < 8; mode = mode + 1) begin
            pexc = (mode == 0) ? 0 : (mode == 1) ? 10 : (mode == 2) ? 40 : (mode == 3) ? 90 : 25;
            for (i = 0; i < 4000; i = i + 1) begin
                w  = ($urandom_range(0, 99) < ((mode == 4) ? 85 : 35));
                dd = rdata($urandom);
                ca = ($urandom_range(0, 7) == 0) ? $urandom_range(0, 8) : $urandom;
                if ($urandom_range(0, 11) == 0 && r_compare != 0) begin
                    // aim the counter just below the compare value (timer interrupt)
                    w = 1; dd = r_compare - $urandom_range(0, 5);
                    drive(0, 1, 5'd9, rraddr(0), dd, rexc(pexc), $urandom, ca, $urandom);
                end else if ($urandom_range(0, 13) == 0) begin
                    // compare close to count
                    drive(0, 1, 5'd11, rraddr(0), r_count + $urandom_range(1, 6), rexc(pexc), $urandom, ca, $urandom);
                end else begin
                    drive(($urandom_range(0, 149) == 0), w, rwaddr(0), rraddr(0), dd, rexc(pexc), $urandom, ca, $urandom);
                end
                // keep reset >=1 edge when asserted: the next drive() releases it automatically
            end
        end
        for (k = 0; k < 4; k = k + 1) idle_cycle;
        $finish;
    end

    final begin
        $display("Hint: reference timer_int_o high in %0d clock cycles", n_timer);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
    initial begin #20000000; $display("TIMEOUT"); $finish; end
endmodule
