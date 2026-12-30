`timescale 1ns/1ps
// Testbench for the 8x4 dual-port RAM (TopModule vs RefModule).
// Strict: registered read (1-cycle latency, read-before-write on a same-address collision), hold when read_en is low,
//         async reset of read_data (checked between clock edges, also for a reset pulse that contains no posedge),
//         never-written locations read 0 after the initial reset.
// Lenient (spec leaves open): addresses >= 8 are only driven while the corresponding enable is low;
//         after a mid-run reset, locations that were written before the reset are not read again until rewritten
//         (the spec only says reset clears read_data; "initialised to 0000" does not say whether a later reset
//         clears the array); write_en is low at the instant rst_n rises (some designs treat posedge rst_n as an event).
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                  // posedges at 5, 15, 25, ...

    reg        rst_n = 1;
    reg        read_en = 0, write_en = 0;
    reg  [7:0] read_addr = 0, write_addr = 0;
    reg  [3:0] write_data = 0;
    wire [3:0] rd_r, rd_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(rd_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en),
                     .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(rd_d));

    integer errors = 0, samples = 0;
    reg en_cmp = 0;
    always @(posedge clk) if (!rst_n) en_cmp <= 1'b1;

    task automatic check(input integer tag);
        begin
            if (en_cmp) begin
                samples = samples + 1;
                if (rd_r !== rd_d) begin
                    errors = errors + 1;
                    if (errors <= 5) $display("MISMATCH t=%0t tag=%0d read_data ref=%h dut=%h", $time, tag, rd_r, rd_d);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        #0.5 check(1);
        #1.0 check(2);
        #1.5 check(3);
        #3.0 check(4);
        #3.0 check(5);
    end

    // location state: 0 = never written (reads 0), 1 = written, 2 = written before a reset (not read until rewritten)
    reg [1:0] st [0:7];
    integer ii;
    initial for (ii = 0; ii < 8; ii = ii + 1) st[ii] = 0;
    always @(posedge clk) if (rst_n && write_en && write_addr < 8) st[write_addr[2:0]] <= 2'd1;
    task automatic mark_reset;
        integer a;
        for (a = 0; a < 8; a = a + 1) if (st[a] == 2'd1) st[a] = 2'd2;
    endtask

    // ---------------- helpers ----------------
    // one cycle: inputs change 1 ns after the next posedge; a read of an "ambiguous" location is dropped
    task automatic drive(input we, input [7:0] wa, input [3:0] wd, input re, input [7:0] ra);
        begin
            @(posedge clk); #1;
            write_en = we; write_addr = wa; write_data = wd;
            read_en = re && (ra < 8) && (st[ra[2:0]] != 2'd2);
            read_addr = ra;
        end
    endtask
    task automatic wr(input [2:0] a, input [3:0] d); drive(1, {5'b0, a}, d, 0, $urandom); endtask
    task automatic rd(input [2:0] a);               drive(0, $urandom, $urandom, 1, {5'b0, a}); endtask
    task automatic idle(input integer n);
        integer k;
        for (k = 0; k < n; k = k + 1) drive(0, $urandom, $urandom, 0, $urandom);
    endtask

    // random cycle: pw/pr percent, pc = percent chance that a read targets the written address
    task automatic rnd(input integer n, input integer pw, input integer pr, input integer pc);
        integer k;
        reg we, re;
        reg [7:0] wa, ra;
        begin
            for (k = 0; k < n; k = k + 1) begin
                we = (($urandom % 100) < pw);
                re = (($urandom % 100) < pr);
                wa = we ? {5'b0, 3'($urandom)} : 8'($urandom);
                ra = re ? {5'b0, 3'($urandom)} : 8'($urandom);
                if (we && re && (($urandom % 100) < pc)) ra = wa;
                drive(we, wa, (($urandom % 4) == 0) ? 4'h0 : 4'($urandom), re, ra);
            end
        end
    endtask

    // reset asserted aoff ns after the next posedge, kept for ncyc posedges, released roff ns after a posedge.
    // traffic: 0 none, 1 random enables/addresses (<8) during reset.  write_en is low when rst_n rises.
    task automatic do_reset(input integer ncyc, input real aoff, input real roff, input integer traffic);
        integer k;
        begin
            @(posedge clk); #(aoff);
            rst_n = 0; mark_reset;
            #0.2 check(20);
            #0.3 check(21);
            for (k = 0; k < ncyc; k = k + 1) begin
                @(posedge clk); #1;
                if (traffic != 0) begin
                    write_en = $urandom; write_addr = {5'b0, 3'($urandom)}; write_data = $urandom;
                    read_en  = $urandom; read_addr  = {5'b0, 3'($urandom)};
                end
            end
            write_en = 0;
            #(roff - 1.0);
            rst_n = 1;
            #0.3 check(22);
            #0.5;
            // inputs for the next edge (a write may happen on the first edge after the release)
            write_en = $urandom; write_addr = {5'b0, 3'($urandom)}; write_data = $urandom;
            read_en = 0;
        end
    endtask

    // reset pulse that contains NO clock edge: only the async clear of read_data is observable
    task automatic glitch_reset;
        reg we_sv;
        begin
            @(posedge clk); #2.0;
            we_sv = write_en; write_en = 0;                      // write_en low at both reset edges
            rst_n = 0; mark_reset;
            #0.2 check(23);
            #1.3 check(24);
            rst_n = 1;
            #0.3 check(25);
            write_en = we_sv;                                    // pending write for the next posedge
            if (read_en && st[read_addr[2:0]] == 2'd2) read_en = 0;   // pending read of a location that became ambiguous
            #1.5 check(26);
        end
    endtask

    integer i, j, k, p, q;

    initial begin
        // initial reset: falling edge at 1 ns, held over 3 posedges, write_en low when it is released
        #1.0 rst_n = 0;
        write_en = 1; write_addr = 3; write_data = 4'hF; read_en = 1; read_addr = 5;
        @(posedge clk); @(posedge clk); @(posedge clk); #1;
        write_en = 0;
        #3.0 rst_n = 1;

        // ---- 1. every location reads 0 after reset; read_en low holds ----
        rd(0); rd(1); rd(2); rd(3); rd(4); rd(5); rd(6); rd(7);
        rd(7); rd(0); idle(2);
        for (i = 7; i >= 0; i = i - 1) rd(i);
        idle(3);

        // ---- 2. write every location with a distinct value, read back ----
        for (i = 0; i < 8; i = i + 1) wr(i, 4'(i * 2 + 1));
        for (i = 0; i < 8; i = i + 1) rd(i);
        for (i = 7; i >= 0; i = i - 1) rd(i);
        // read-after-write on consecutive cycles
        for (i = 0; i < 8; i = i + 1) begin wr(i, 4'(15 - i)); rd(i); end
        // all 16 data values at the same location
        for (i = 0; i < 16; i = i + 1) begin wr(5, 4'(i)); rd(5); rd(5); end
        // read_en low -> read_data holds although the location is overwritten / the address changes
        wr(2, 4'h9); rd(2); idle(1);
        wr(2, 4'h6); drive(0, 8'd0, 4'h0, 0, 8'd2); drive(1, 8'd2, 4'hA, 0, 8'd2); idle(2); drive(0, 8'd0, 4'h0, 0, 8'd77);
        rd(2); idle(2);
        // write_en low: nothing is written even though write_addr / write_data change
        for (i = 0; i < 8; i = i + 1) drive(0, {5'b0, 3'(i)}, 4'hE, 0, 8'd0);
        for (i = 0; i < 8; i = i + 1) rd(i);
        // same-cycle read and write: same address (read returns the OLD value), different addresses
        for (i = 0; i < 8; i = i + 1) begin
            drive(1, {5'b0, 3'(i)}, 4'(i ^ 4'hA), 1, {5'b0, 3'(i)});
            rd(i);
            drive(1, {5'b0, 3'(i)}, 4'(i ^ 4'h5), 1, {5'b0, 3'(i + 1)});
            rd(i);
            drive(1, {5'b0, 3'(i)}, 4'h0, 1, {5'b0, 3'(i)});
            drive(0, 8'd0, 4'h0, 1, {5'b0, 3'(i)});
        end
        // back-to-back writes to the same address, with a read in between
        drive(1, 8'd4, 4'h1, 0, 8'd0); drive(1, 8'd4, 4'h2, 1, 8'd4); drive(1, 8'd4, 4'h3, 1, 8'd4);
        drive(1, 8'd4, 4'h4, 1, 8'd4); drive(0, 8'd0, 4'h0, 1, 8'd4); rd(4);
        // writing 0 over a non-zero location
        wr(6, 4'hF); rd(6); wr(6, 4'h0); rd(6);
        idle(2);

        // ---- 3. resets in directed states ----
        wr(1, 4'h7); wr(2, 4'h8); rd(1); rd(2);
        do_reset(1, 3.0, 4.0, 0);                 // read_data cleared between edges, reset spans one posedge
        idle(2); rd(0); rd(4); rd(7); rd(1);      // never-written locations are still 0 (0, 4.. except those written)
        wr(3, 4'hC); wr(1, 4'h3); rd(3); rd(1); idle(1);
        do_reset(2, 6.5, 2.0, 1);                 // with traffic inside the reset
        wr(5, 4'h5); rd(5); wr(0, 4'hD); rd(0);
        glitch_reset;                              // reset pulse with no clock edge, read_data was non-zero
        idle(2); wr(7, 4'hB); rd(7); idle(1);
        wr(0, 4'h8); rd(0);
        glitch_reset;
        idle(1);
        wr(2, 4'h2); rd(2);
        do_reset(3, 1.0, 8.0, 1);
        for (i = 0; i < 8; i = i + 1) begin wr(i, 4'(i + 1)); rd(i); end
        do_reset(1, 8.5, 1.5, 0);                 // reset very late in the cycle, spans one posedge
        for (i = 0; i < 8; i = i + 1) begin wr(i, 4'(i + 9)); rd(i); end
        idle(2);

        // ---- 4. random traffic (many address collisions) ----
        rnd(1500, 50, 50, 40);
        rnd(1500, 90, 90, 50);
        rnd(1500, 20, 80, 30);
        rnd(1500, 80, 20, 30);
        rnd(1500, 100, 100, 70);
        rnd(1500, 30, 30, 20);
        rnd(1500, 60, 60, 80);

        // ---- 5. random traffic with random resets ----
        for (k = 0; k < 250; k = k + 1) begin
            p = 20 + ($urandom % 80); q = 20 + ($urandom % 80);
            rnd(3 + ($urandom % 40), p, q, 40);
            if ($urandom % 5 == 0) glitch_reset;
            else do_reset(1 + ($urandom % 3), 1.0 + ($urandom % 8), 2.0 + ($urandom % 6), $urandom % 2);
            rnd(5 + ($urandom % 30), p, q, 40);
        end
        rnd(1500, 55, 55, 40);
        idle(4);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin #500000000; $display("TIMEOUT"); $finish; end
endmodule
