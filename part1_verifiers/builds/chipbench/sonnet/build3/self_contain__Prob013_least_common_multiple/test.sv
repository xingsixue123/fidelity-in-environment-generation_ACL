`timescale 1ns/1ps
// Testbench: LCM / GCD of two 8-bit numbers (iterative reduction until A==B, then one dedicated Finish cycle).
//
// What is pinned down by the prompt and checked here:
//   * a request is a single-cycle vld_in pulse (A, B valid only in that cycle; random garbage, including 0, otherwise);
//     operands are 1..255 (zero has no GCD), new requests are only issued when the unit is idle (>= 3 idle cycles after
//     vld_out has dropped);
//   * exactly one single-cycle vld_out pulse per request, no pulse otherwise, with lcm_out/mcd_out correct in that cycle;
//     lcm_out/mcd_out are NOT checked while vld_out is low;
//   * latency is data dependent (one subtraction per cycle): the pulse must appear exactly (m + c) edges after the edge
//     that samples vld_in, where m = number of subtractions of the iterative reduction and c is a constant structural
//     offset. The prompt's wording ("vld_out one clock cycle after equality is reached") admits two readings (outputs
//     visible in the FINISH cycle: c=1, or registered at the end of the FINISH cycle: c=2). A calibration request at the
//     start measures which of the two the DUT uses (relative to the reference, c=2); the DUT must then match the
//     reference cycle-exactly (shifted by that one cycle if c=1) for ALL further requests. Any other offset, or an
//     inconsistent offset, is an error.
//   * reset (sync/async not specified): masked for 22 ns after assertion, reset held >= 30 ns; an aborted
//     computation must not produce a pulse afterwards and the unit must work normally after release.
module tb;
    reg  clk = 0;
    always #5 clk = ~clk;       // posedge at 5, 15, ...

    reg         rst_n, vld_in;
    reg  [7:0]  A, B;
    wire [15:0] r_lcm, d_lcm;
    wire [7:0]  r_mcd, d_mcd;
    wire        r_vld, d_vld;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(r_lcm), .mcd_out(r_mcd), .vld_out(r_vld));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(d_lcm), .mcd_out(d_mcd), .vld_out(d_vld));

    // DUT outputs delayed by one clock cycle (value of the previous cycle, captured 0.25 ns before each rising edge)
    reg         d1_vld = 0;
    reg  [15:0] d1_lcm = 0;
    reg  [7:0]  d1_mcd = 0;
    always @(negedge clk) begin
        #4.75;
        d1_vld = d_vld; d1_lcm = d_lcm; d1_mcd = d_mcd;
    end

    integer mode = 0;           // 0: DUT aligned with the reference, 1: DUT outputs one cycle earlier (compared via d1_*)
    wire        a_vld = mode ? d1_vld : d_vld;
    wire [15:0] a_lcm = mode ? d1_lcm : d_lcm;
    wire [7:0]  a_mcd = mode ? d1_mcd : d_mcd;

    integer errors  = 0;
    integer samples = 0;
    reg     chk     = 0;
    reg     mask    = 0;

    reg [24:0] exp_v;
    reg [24:0] got_v;
    initial begin
        #0.5;
        forever begin
            #1;
            if (chk && !mask) begin
                samples = samples + 1;
                exp_v = {r_vld, r_vld ? r_lcm : 16'd0, r_vld ? r_mcd : 8'd0};
                got_v = {a_vld, r_vld ? a_lcm : 16'd0, r_vld ? a_mcd : 8'd0};
                if (exp_v !== got_v) begin
                    errors = errors + 1;
                    if (errors <= 10)
                        $display("MISMATCH t=%0t exp vld=%b lcm=%0d mcd=%0d  got vld=%b lcm=%0d mcd=%0d (mode %0d)",
                                 $time, r_vld, r_lcm, r_mcd, a_vld, a_lcm, a_mcd, mode);
                end
            end
        end
    end

    // ---------------- calibration monitor ----------------
    reg  cal_on = 0, seen_r = 0, seen_d = 0;
    time t_r, t_d;
    always @(posedge r_vld) if (cal_on && !seen_r) begin seen_r = 1; t_r = $time; end
    always @(posedge d_vld) if (cal_on && !seen_d) begin seen_d = 1; t_d = $time; end

    // ---------------- helpers (all called at posedge+2) ----------------
    reg [31:0] lf = 32'hDEC0_DE01;
    function [31:0] rnd(input dummy);
        begin
            lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
            lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
            lf = {lf[30:0], lf[31] ^ lf[21] ^ lf[1] ^ lf[0]};
            rnd = lf;
        end
    endfunction

    task idle_cycle;
        begin A = rnd(0); B = rnd(0); @(posedge clk); #2; end
    endtask

    task wait_done;                       // until the reference pulse is over, then 3 idle cycles
        integer n;
        reg seen;
        begin
            seen = 0; n = 0;
            while (n < 800 && !(seen && !r_vld)) begin
                idle_cycle; n = n + 1;
                if (r_vld) seen = 1;
            end
            repeat (3) idle_cycle;
        end
    endtask

    task request(input [7:0] a, input [7:0] b);
        begin
            A = a; B = b; vld_in = 1;
            @(posedge clk); #2;
            vld_in = 0; A = rnd(0); B = rnd(0);
            wait_done;
        end
    endtask

    task do_reset(input integer hold);
        integer hh;
        begin
            hh = hold; if (hh < 30) hh = 30;
            if (((2 + hh) % 5) == 0) hh = hh + 1;
            rst_n = 0; mask = 1;
            #22 mask = 0;
            #(hh - 22) rst_n = 1;
            @(posedge clk); #2;
        end
    endtask

    task abort_request(input [7:0] a, input [7:0] b, input integer ncycles, input integer hold);
        begin
            A = a; B = b; vld_in = 1;
            @(posedge clk); #2;
            vld_in = 0; A = rnd(0); B = rnd(0);
            repeat (ncycles) idle_cycle;
            do_reset(hold);
            repeat (8) idle_cycle;            // no pulse is expected
        end
    endtask

    integer i, k, ia, ib;
    reg [7:0] ra, rb;
    initial begin
        rst_n = 1; vld_in = 0; A = 0; B = 0;
        #1 rst_n = 0; mask = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1; mask = 0;
        repeat (4) begin @(posedge clk); #2; end

        // ---- calibration request (not compared) ----
        cal_on = 1;
        request(8'd36, 8'd60);
        cal_on = 0;
        if (!seen_r) begin errors = errors + 1; $display("TB internal error: reference gave no pulse"); end
        else if (!seen_d) begin errors = errors + 1; $display("ERROR: DUT produced no vld_out pulse for the calibration request"); end
        else if (t_r == t_d) mode = 0;
        else if (t_r == t_d + 10) mode = 1;
        else begin errors = errors + 1; $display("ERROR: DUT latency differs from the accepted readings by %0d ns (ref pulse at %0t, dut at %0t)", t_r - t_d, t_r, t_d); end
        do_reset(30);
        repeat (4) idle_cycle;
        chk = 1;

        // ---- directed requests ----
        request(8'd36, 8'd60);
        request(8'd1, 8'd1);
        request(8'd7, 8'd7);
        request(8'd255, 8'd255);
        request(8'd1, 8'd2);
        request(8'd2, 8'd1);
        request(8'd255, 8'd1);
        request(8'd1, 8'd255);
        request(8'd254, 8'd255);
        request(8'd255, 8'd254);
        request(8'd128, 8'd64);
        request(8'd64, 8'd128);
        request(8'd12, 8'd18);
        request(8'd18, 8'd12);
        request(8'd35, 8'd14);
        request(8'd97, 8'd89);
        request(8'd89, 8'd97);
        request(8'd200, 8'd100);
        request(8'd100, 8'd200);
        request(8'd240, 8'd160);
        request(8'd17, 8'd255);
        request(8'd255, 8'd17);
        request(8'd15, 8'd45);
        request(8'd100, 8'd100);
        request(8'd3, 8'd254);
        request(8'd254, 8'd3);
        request(8'd253, 8'd127);
        request(8'd170, 8'd85);
        request(8'd221, 8'd187);
        request(8'd2, 8'd2);
        request(8'd4, 8'd6);
        request(8'd16, 8'd24);

        // gcd values/lcm ranges: all pairs of a small grid
        for (ia = 1; ia <= 12; ia = ia + 1)
            for (ib = 1; ib <= 12; ib = ib + 1)
                request(ia[7:0], ib[7:0]);

        // idle gaps of different lengths
        repeat (20) idle_cycle;
        request(8'd48, 8'd18);
        repeat (1) idle_cycle;
        request(8'd18, 8'd48);

        // ---- reset in the middle of a computation ----
        abort_request(8'd255, 8'd1, 5, 30);       // long computation aborted early
        request(8'd36, 8'd60);                    // works afterwards
        abort_request(8'd255, 8'd1, 100, 33);     // aborted late
        request(8'd250, 8'd25);
        abort_request(8'd12, 8'd18, 0, 30);       // reset right after the request edge
        request(8'd12, 8'd18);
        abort_request(8'd12, 8'd18, 3, 40);       // m=2 -> reset during/just before FINISH
        abort_request(8'd12, 8'd18, 4, 40);
        abort_request(8'd12, 8'd18, 5, 40);
        abort_request(8'd12, 8'd18, 6, 40);
        request(8'd90, 8'd24);
        abort_request(8'd7, 8'd7, 1, 31);
        abort_request(8'd7, 8'd7, 2, 31);
        abort_request(8'd7, 8'd7, 3, 31);
        abort_request(8'd7, 8'd7, 4, 31);
        request(8'd7, 8'd21);
        // reset while idle, and reset while the (reference) pulse is high
        do_reset(35);
        repeat (3) idle_cycle;
        request(8'd9, 8'd6);
        A = 8'd10; B = 8'd4; vld_in = 1; @(posedge clk); #2; vld_in = 0;
        k = 0;
        while (!r_vld && k < 100) begin idle_cycle; k = k + 1; end
        do_reset(30);
        repeat (8) idle_cycle;
        request(8'd10, 8'd4);

        // ---- random requests ----
        for (i = 0; i < 700; i = i + 1) begin
            ra = rnd(0);
            rb = rnd(0);
            case (rnd(0) % 16)
                0: rb = ra;
                1: rb = ra >> 1;
                2: ra = ra % 16;
                3: begin ra = ra % 16; rb = rb % 16; end
                4: ra = 8'd255 - (ra % 4);
                5: rb = 8'd1 + (rb % 3);
                6: begin rb = ra; ra = ra << 1; end
                7: rb = (ra % 16) * (rb % 8);
                default: ;
            endcase
            if (ra == 0) ra = 8'd1;
            if (rb == 0) rb = 8'd1;
            request(ra, rb);
            k = rnd(0) % 32;
            if (k == 0) repeat (1 + rnd(0) % 6) idle_cycle;
            if (k == 1) begin
                ra = rnd(0); if (ra == 0) ra = 8'd1;
                rb = rnd(0); if (rb == 0) rb = 8'd1;
                abort_request(ra, rb, rnd(0) % 20, 30 + rnd(0) % 20);
            end
        end
        repeat (10) idle_cycle;
        #20;
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);

    initial begin
        #200000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
