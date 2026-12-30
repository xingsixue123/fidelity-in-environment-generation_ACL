`timescale 1ns/1ps
// Testbench for LCM/GCD FSM.
//  - vld_out compared at every sample (from the first clock edge on, except between an async-looking reset assertion and the
//    next clock edge, since the prompt does not say whether reset is asynchronous);
//  - lcm_out / mcd_out compared whenever the reference has vld_out = 1 (values outside the valid pulse are unspecified).
//  - operands are never zero; A/B are scrambled every cycle in which vld_in is low (inputs are only valid with vld_in);
//    vld_in is only issued while the machine is idle (reference state IDLE, vld_out low) or while reset is low.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;                       // posedges at 5,15,25,...

    reg         rst_n;
    reg  [7:0]  A, B;
    reg         vld_in;
    wire [15:0] lcm_r, lcm_d;
    wire [7:0]  mcd_r, mcd_d;
    wire        vld_r, vld_d;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_r), .mcd_out(mcd_r), .vld_out(vld_r));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in), .lcm_out(lcm_d), .mcd_out(mcd_d), .vld_out(vld_d));

    integer errors = 0, samples = 0;
    reg rst_at_edge = 0;
    always @(posedge clk) rst_at_edge <= rst_n;   // reset level seen by the latest clock edge (value before the edge's NBA)

    task automatic check(input integer tag);
        reg bad;
        begin
            if (!(rst_n === 1'b0 && rst_at_edge === 1'b1)) begin   // skip: reset asserted since last edge but not yet clocked
                samples = samples + 1;
                bad = 0;
                if (vld_r !== vld_d) bad = 1;
                if (vld_r === 1'b1 && (lcm_r !== lcm_d || mcd_r !== mcd_d)) bad = 1;
                if (bad) begin
                    errors = errors + 1;
                    if (errors <= 5)
                        $display("MISMATCH t=%0t tag=%0d vld ref=%b dut=%b lcm ref=%0d dut=%0d mcd ref=%0d dut=%0d (A=%0d B=%0d)",
                                 $time, tag, vld_r, vld_d, lcm_r, lcm_d, mcd_r, mcd_d, A, B);
                end
            end
        end
    endtask

    always @(posedge clk) begin
        #4 check(1);
        #5 check(2);
    end

    // ---------------- stimulus helpers (all actions at posedge+1) ----------------
    task automatic tick; begin @(posedge clk); #1; end endtask
    task automatic scramble; begin A = $urandom; B = $urandom; end endtask
    task automatic idle(input integer n);
        integer j;
        begin for (j = 0; j < n; j = j + 1) begin scramble; tick; end end
    endtask

    // present one request (vld_in high for exactly one cycle) ; after return we are at +1 after the edge that sampled it
    task automatic req(input [7:0] a, input [7:0] b);
        begin
            A = a; B = b; vld_in = 1; tick;
            vld_in = 0; scramble;
        end
    endtask

    // complete operation: request, wait for the valid pulse (ref based), then 'gap' idle cycles (gap>=1)
    task automatic op(input [7:0] a, input [7:0] b, input integer gap);
        integer guard;
        begin
            req(a, b);
            guard = 0;
            while (vld_r !== 1'b1 && guard < 1000) begin scramble; tick; guard = guard + 1; end
            idle(gap);
        end
    endtask

    // request, then reset after n more cycles, held for rlen cycles
    task automatic abort_op(input [7:0] a, input [7:0] b, input integer n, input integer rlen, input integer vld_during);
        integer j;
        begin
            req(a, b);
            idle(n);
            rst_n = 0;
            for (j = 0; j < rlen; j = j + 1) begin
                if (vld_during != 0 && j == 0) begin A = $urandom | 1; B = $urandom | 1; vld_in = 1; end
                else begin vld_in = 0; scramble; end
                tick;
            end
            vld_in = 0; scramble;
            rst_n = 1;
        end
    endtask

    function automatic [7:0] rnd_nz(input integer dummy);
        reg [7:0] v;
        begin v = $urandom; if (v == 0) v = 8'd1; rnd_nz = v; end
    endfunction

    integer i, j, k, a_i, b_i, g, x, y, n;
    reg [7:0] ra, rb;

    initial begin
        rst_n = 0; vld_in = 0; A = 0; B = 0;
        @(posedge clk); #1;
        tick; tick;
        // a request during reset must be ignored
        A = 8'd12; B = 8'd18; vld_in = 1; tick; tick; vld_in = 0; scramble;
        rst_n = 1;
        idle(30);                                  // no spurious valid pulse after reset

        // ---- directed corner cases ----
        op(8'd12, 8'd18, 2);
        op(8'd7,  8'd7,  3);                       // equal operands: zero subtractions
        op(8'd1,  8'd1,  1);
        op(8'd255, 8'd255, 2);
        op(8'd255, 8'd1, 2);                       // longest run
        op(8'd1,  8'd255, 2);
        op(8'd255, 8'd254, 2);
        op(8'd254, 8'd255, 2);
        op(8'd128, 8'd255, 1);
        op(8'd255, 8'd128, 1);
        op(8'd250, 8'd100, 4);
        op(8'd100, 8'd250, 4);
        op(8'd17, 8'd13, 1);
        op(8'd2, 8'd4, 1);
        op(8'd4, 8'd2, 1);
        op(8'd2, 8'd3, 1);
        op(8'd3, 8'd2, 1);
        op(8'd85, 8'd170, 1);
        op(8'd255, 8'd85, 1);
        op(8'd240, 8'd180, 1);
        op(8'd251, 8'd241, 1);                     // large coprime primes -> lcm 60491, gcd 1
        op(8'd255, 8'd253, 1);                     // large lcm (64515)
        op(8'd1, 8'd2, 1);

        // ---- exhaustive small operands ----
        for (a_i = 1; a_i <= 20; a_i = a_i + 1)
            for (b_i = 1; b_i <= 20; b_i = b_i + 1)
                op(a_i[7:0], b_i[7:0], 1 + ((a_i + b_i) % 3));

        // ---- one operand sweeps the full range ----
        for (a_i = 1; a_i <= 255; a_i = a_i + 1) begin
            op(a_i[7:0], rnd_nz(0), 1 + (a_i % 2));
            op(rnd_nz(0), a_i[7:0], 1 + (a_i % 3));
        end
        for (a_i = 1; a_i <= 255; a_i = a_i + 1) begin
            op(a_i[7:0], 8'd1 + (a_i[7:0] % 8'd13), 1);
            op(8'd255 - a_i[7:0] + 8'd1, a_i[7:0], 1);
        end

        // ---- random operands with a forced common factor (large gcd) and plain random ----
        for (i = 0; i < 600; i = i + 1) begin
            g = 1 + ($urandom % 31);
            x = 1 + ($urandom % (255 / g));
            y = 1 + ($urandom % (255 / g));
            op((g * x), (g * y), 1 + ($urandom % 4));
            op(rnd_nz(0), rnd_nz(0), 1 + ($urandom % 3));
        end
        // small-number random (short runs, many pulses)
        for (i = 0; i < 400; i = i + 1)
            op(1 + ($urandom % 12), 1 + ($urandom % 12), 1 + ($urandom % 3));

        // ---- long idle stretches: no stray pulses ----
        idle(300);

        // ---- reset while idle, and reset with a request in the same cycle ----
        rst_n = 0; scramble; tick; scramble; tick; rst_n = 1; idle(5);
        op(8'd9, 8'd6, 2);

        // ---- reset in the middle of an operation at every point of the timeline ----
        for (n = 0; n <= 9; n = n + 1) begin
            abort_op(8'd12, 8'd18, n, 1 + (n % 3), 0);   // 12,18: 2 subtractions; pulse would follow edge e4
            idle(12);                                    // no pulse may appear after the abort
            op(8'd15, 8'd10, 2);                         // machine works again after the reset
        end
        for (n = 0; n <= 5; n = n + 1) begin
            abort_op(8'd7, 8'd7, n, 1 + (n % 2), n % 2);
            idle(8);
            op(8'd21, 8'd14, 1);
        end
        for (n = 0; n < 40; n = n + 3) begin
            abort_op(8'd255, 8'd1, n, 2, 0);
            idle(5);
            op(8'd35, 8'd49, 1);
        end
        // reset exactly in the cycle where valid would be high, and during the pulse
        abort_op(8'd8, 8'd12, 4, 1, 0); idle(10); op(8'd8, 8'd12, 1);
        abort_op(8'd8, 8'd12, 5, 1, 0); idle(10); op(8'd8, 8'd12, 1);
        // reset asserted between clock edges (released after an edge, held over at least one edge)
        req(8'd30, 8'd45); idle(3);
        @(negedge clk); #2 rst_n = 0; #1;
        @(posedge clk); #1 rst_n = 1; idle(25);
        op(8'd30, 8'd45, 2);
        // request on the very first cycle after reset release
        rst_n = 0; scramble; tick; tick;
        rst_n = 1; A = 8'd14; B = 8'd21; vld_in = 1; tick; vld_in = 0; scramble;
        while (vld_r !== 1'b1) begin scramble; tick; end
        idle(3);

        // ---- random traffic with random resets ----
        for (i = 0; i < 6000; i = i + 1) begin
            scramble; vld_in = 0;
            if (($urandom % 40) == 0) rst_n = 0;
            else if (rst_n === 1'b0 && ($urandom % 2)) rst_n = 1;
            if (ref_i.state == 2'd0 && vld_r === 1'b0 && ($urandom % 3) == 0) begin
                case ($urandom % 3)
                    0: begin A = 1 + ($urandom % 9); B = 1 + ($urandom % 9); end
                    1: begin g = 1 + ($urandom % 15); A = g * (1 + ($urandom % (255 / g))); B = g * (1 + ($urandom % (255 / g))); end
                    default: begin A = rnd_nz(0); B = rnd_nz(0); end
                endcase
                vld_in = 1;
            end
            else if (rst_n === 1'b0 && ($urandom % 3) == 0) begin A = rnd_nz(0); B = rnd_nz(0); vld_in = 1; end
            tick;
        end
        vld_in = 0; rst_n = 1;
        idle(40);
        // drain: finish with a completed operation
        op(8'd96, 8'd36, 5);
        idle(10);
        $finish;
    end

    final $display("Mismatches: %0d in %0d samples", errors, samples);
    initial begin #2000000000; $display("TIMEOUT"); $finish; end
endmodule
