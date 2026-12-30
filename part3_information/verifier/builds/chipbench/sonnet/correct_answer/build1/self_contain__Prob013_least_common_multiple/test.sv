`timescale 1ns/1ps
// Testbench: LCM/GCD sequential unit. Cycle-exact vld_out; lcm_out/mcd_out compared whenever the
// reference vld_out is high. Reset style (sync/async) is not specified: reset is always held low
// across at least one posedge and samples between a reset assertion and the next posedge are skipped.
// Operands are never zero; requests are only issued while the unit is idle.
module tb;
    reg clk = 1'b0;
    always #5 clk = ~clk;

    reg         rst_n;
    reg  [7:0]  A, B;
    reg         vld_in;
    wire [15:0] r_lcm, d_lcm;
    wire [7:0]  r_mcd, d_mcd;
    wire        r_vld, d_vld;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(r_lcm), .mcd_out(r_mcd), .vld_out(r_vld));
    TopModule dut   (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(d_lcm), .mcd_out(d_mcd), .vld_out(d_vld));

    integer seed   = 32'h13572468;
    integer errors = 0;
    integer nsamp  = 0;
    reg     chk    = 1'b0;
    reg     rst_at_edge = 1'b1;
    reg     bad;

    always @(posedge clk) rst_at_edge = rst_n;

    function integer rn(input integer m);
        integer x;
        begin
            x  = $random(seed);
            x  = x & 32'h7fffffff;
            rn = x % m;
        end
    endfunction

    function integer nsub(input [7:0] a0, input [7:0] b0);
        integer a, b, n;
        begin
            a = a0; b = b0; n = 0;
            while (a != b && a > 0 && b > 0) begin
                if (a > b) a = a - b; else b = b - a;
                n = n + 1;
            end
            nsub = n;
        end
    endfunction

    task sample;
        begin
            if (chk && !(rst_at_edge === 1'b1 && rst_n === 1'b0)) begin
                nsamp = nsamp + 1;
                bad = (r_vld !== d_vld);
                if (r_vld === 1'b1 && (r_lcm !== d_lcm || r_mcd !== d_mcd)) bad = 1'b1;
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 8)
                        $display("ERR t=%0d A=%0d B=%0d ref vld=%b lcm=%0d mcd=%0d | dut vld=%b lcm=%0d mcd=%0d", $time,
                                 A, B, r_vld, r_lcm, r_mcd, d_vld, d_lcm, d_mcd);
                end
            end
        end
    endtask

    task step(input ra, input rb, input v, input [7:0] a, input [7:0] b);
        begin
            @(posedge clk);
            #1 sample;
            #2 begin rst_n = ra; vld_in = v; A = a; B = b; end
            #1 sample;
            #2 rst_n = rb;
            #1 sample;
            #2 sample;
        end
    endtask

    task idle1;                      // idle cycle with garbage operands (vld_in low)
        begin
            step(1'b1, 1'b1, 1'b0, rn(256), rn(256));
        end
    endtask

    task idle(input integer n);
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) idle1;
        end
    endtask

    // reset for h edges; style rt 0: low from t0+3, 1: falls at t0+6. vld_in is presented (ignored)
    task do_reset(input integer rt, input integer h, input v);
        integer i;
        begin
            for (i = 0; i < h; i = i + 1) begin
                if (i == 0 && rt == 1) step(1'b1, 1'b0, v, rn(255) + 1, rn(255) + 1);
                else                   step(1'b0, 1'b0, v, rn(255) + 1, rn(255) + 1);
            end
        end
    endtask

    // one request, wait for the (reference) result pulse, then 'gap' extra idle cycles
    task req(input [7:0] a, input [7:0] b, input integer gap);
        integer cnt;
        reg seen;
        begin
            step(1'b1, 1'b1, 1'b1, a, b);
            cnt = 0; seen = 1'b0;
            while (!seen && cnt < 700) begin
                idle1;
                cnt = cnt + 1;
                if (r_vld === 1'b1) seen = 1'b1;
            end
            idle(gap);
        end
    endtask

    // request, then reset after 'rdelay' idle cycles, then wait long enough for a stale result
    task req_rst(input [7:0] a, input [7:0] b, input integer rdelay, input integer rt, input integer h, input v);
        begin
            step(1'b1, 1'b1, 1'b1, a, b);
            idle(rdelay);
            do_reset(rt, h, v);
            idle(nsub(a, b) + 8);
        end
    endtask

    task rreq;                       // random request with random operand magnitudes
        reg [7:0] a, b;
        integer wa, wb;
        begin
            wa = 1 + rn(8); wb = 1 + rn(8);
            a = rn(256) >> (8 - wa); if (a == 0) a = 1;
            b = rn(256) >> (8 - wb); if (b == 0) b = 1;
            if (rn(10) == 0) b = a;
            if (rn(12) == 0) b = a * (1 + rn(4));
            if (b == 0) b = 1;
            req(a, b, rn(4));
        end
    endtask

    integer i, j, k, n;
    reg [7:0] ex [0:17];

    initial begin
        rst_n = 1'b1; vld_in = 1'b0; A = 8'd0; B = 8'd0;
        #2 rst_n = 1'b0;
        @(posedge clk);
        #1 chk = 1'b1;
        // reset held with requests presented (ignored)
        step(1'b0, 1'b0, 1'b1, 8'd12, 8'd18);
        step(1'b0, 1'b0, 1'b1, 8'd12, 8'd18);
        idle(6);
        // directed
        req(8'd12, 8'd18, 2);
        req(8'd18, 8'd12, 1);
        req(8'd7, 8'd7, 0);
        req(8'd1, 8'd1, 3);
        req(8'd255, 8'd255, 1);
        req(8'd1, 8'd255, 2);
        req(8'd255, 8'd1, 0);
        req(8'd254, 8'd255, 1);
        req(8'd255, 8'd254, 1);
        req(8'd128, 8'd1, 2);
        req(8'd1, 8'd128, 2);
        req(8'd2, 8'd255, 1);
        req(8'd127, 8'd255, 1);
        req(8'd144, 8'd233, 1);
        req(8'd233, 8'd144, 1);
        req(8'd250, 8'd200, 1);
        req(8'd17, 8'd34, 1);
        req(8'd34, 8'd17, 1);
        req(8'd16, 8'd24, 1);
        // all small pairs
        for (i = 1; i <= 20; i = i + 1)
            for (j = 1; j <= 20; j = j + 1)
                req(i[7:0], j[7:0], (i + j) % 3);
        // extreme / boundary operands
        ex[0] = 1;   ex[1] = 2;   ex[2] = 3;   ex[3] = 5;   ex[4] = 7;   ex[5] = 15;
        ex[6] = 16;  ex[7] = 17;  ex[8] = 63;  ex[9] = 64;  ex[10] = 65; ex[11] = 127;
        ex[12] = 128; ex[13] = 129; ex[14] = 200; ex[15] = 251; ex[16] = 254; ex[17] = 255;
        for (i = 0; i < 18; i = i + 1)
            for (j = 0; j < 18; j = j + 1)
                req(ex[i], ex[j], (i * j) % 4);
        // resets at every point of a computation, three styles
        for (k = 0; k < 3; k = k + 1)
            for (n = 0; n < 22; n = n + 1) begin
                req_rst(8'd13, 8'd21, n, k % 2, 1 + (k == 2), (n % 2));
                req(8'd30, 8'd18, 1);
            end
        for (k = 0; k < 3; k = k + 1)
            for (n = 0; n < 18; n = n + 1) begin
                req_rst(8'd9, 8'd4, n, k % 2, 1 + (k == 2), 1'b0);
                req(8'd15, 8'd10, 0);
            end
        for (n = 0; n < 10; n = n + 1) begin
            req_rst(8'd1, 8'd255, 3 * n, n % 2, 1 + (n % 3), 1'b1);
            req(8'd240, 8'd36, 2);
        end
        req_rst(8'd7, 8'd7, 0, 0, 1, 1'b1); req(8'd4, 8'd6, 1);
        req_rst(8'd7, 8'd7, 1, 1, 2, 1'b0); req(8'd4, 8'd6, 1);
        req_rst(8'd7, 8'd7, 2, 0, 2, 1'b1); req(8'd4, 8'd6, 1);
        req_rst(8'd7, 8'd7, 3, 1, 1, 1'b1); req(8'd4, 8'd6, 1);
        // reset then immediate request on the first edge after the reset is released
        for (n = 0; n < 12; n = n + 1) begin
            step(1'b1, 1'b1, 1'b1, 8'd30 + n, 8'd45);
            idle(n);
            do_reset(n % 2, 1 + (n % 2), 1'b0);
            req(8'd21 + n, 8'd14, n % 3);
        end
        // random requests (a few with random reset)
        for (n = 0; n < 700; n = n + 1) rreq;
        for (n = 0; n < 40; n = n + 1) begin
            i = 1 + rn(255); j = 1 + rn(255);
            req_rst(i[7:0], j[7:0], rn(nsub(i[7:0], j[7:0]) + 5), rn(2), 1 + rn(2), rn(2));
            rreq;
        end
        for (n = 0; n < 500; n = n + 1) rreq;
        idle(6);
        #1 $finish;
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, nsamp);
endmodule
