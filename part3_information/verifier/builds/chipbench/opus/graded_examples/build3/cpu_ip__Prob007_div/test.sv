`timescale 1 ps/1 ps
`default_nettype wire

// Stimulus for the sequential divider.
// cyc(...) drives the inputs (nonblocking, right after a rising edge or mid-phase)
// and then waits for the rising edge that samples them.
// E0 = edge that samples start_i = 1 while idle. Operands are held from E0 up to
// the result edge (E34, or E2 for a zero divisor) and may change freely afterwards
// (result_o must hold while start_i stays 1).
module tb_stim (
    input               clk,
    output logic        rst,
    output logic        signed_div_i,
    output logic [31:0] opdata1_i,
    output logic [31:0] opdata2_i,
    output logic        start_i,
    output logic        annul_i
);
    localparam int P_IDLE = 0, P_ZERO = 1, P_CALC = 2, P_DONE = 3;

    task automatic cyc(input logic st, input logic an, input logic sg, input logic [31:0] a, input logic [31:0] b);
        start_i <= st; annul_i <= an; signed_div_i <= sg; opdata1_i <= a; opdata2_i <= b;
        @(posedge clk);
    endtask

    task automatic cyc_rnd(input logic st, input logic an);
        cyc(st, an, $urandom, $urandom, $urandom);
    endtask

    function automatic int res_edge(input logic [31:0] b);
        return (b == 32'd0) ? 2 : 34;
    endfunction

    // normal operation: start_i = 1 from E0 to the result edge, 'hold' more edges
    // with start_i = 1 (operands changing), then one edge with start_i = 0.
    task automatic op_full(input logic sg, input logic [31:0] a, input logic [31:0] b,
                           input int hold, input logic an_drop = 1'b0);
        int r;
        r = res_edge(b);
        repeat (r + 1) cyc(1'b1, 1'b0, sg, a, b);
        repeat (hold)  cyc_rnd(1'b1, 1'b0);
        cyc_rnd(1'b0, an_drop);
    endtask

    // start_i = 1 at E0..E(d-1), 0 from E(d) through the result edge (1 <= d <= result edge)
    task automatic op_drop(input logic sg, input logic [31:0] a, input logic [31:0] b,
                           input int d, input logic an_last = 1'b0);
        int r;
        r = res_edge(b);
        repeat (d) cyc(1'b1, 1'b0, sg, a, b);
        repeat (r - d) cyc_rnd(1'b0, 1'b0);
        cyc_rnd(1'b0, an_last);
    endtask

    // annul_i = 1 at E(k) (1 <= k <= 33, divisor != 0); start_i at E(k) = keep
    task automatic op_annul(input logic sg, input logic [31:0] a, input logic [31:0] b,
                            input int k, input logic keep);
        repeat (k) cyc(1'b1, 1'b0, sg, a, b);
        cyc(keep, 1'b1, sg, a, b);
    endtask

    // rst asserted mid-phase before E(j), held for m edges (start_i = keep meanwhile)
    task automatic op_reset(input logic sg, input logic [31:0] a, input logic [31:0] b,
                            input int j, input int m, input logic keep);
        repeat (j) cyc(1'b1, 1'b0, sg, a, b);
        #2 rst = 1'b1;
        repeat (m) cyc(keep, 1'b0, sg, a, b);
        #3 rst = 1'b0;
    endtask

    task automatic idle(input int n);
        repeat (n) cyc_rnd(1'b0, ($urandom_range(0, 4) == 0));
    endtask

    // ---------------- random operand generator ----------------
    logic        R_SG;
    logic [31:0] R_A, R_B;
    function automatic logic [31:0] corner();
        case ($urandom_range(0, 11))
            0: return 32'h0000_0000;  1: return 32'h0000_0001;  2: return 32'hFFFF_FFFF;
            3: return 32'h7FFF_FFFF;  4: return 32'h8000_0000;  5: return 32'h8000_0001;
            6: return 32'h0000_0002;  7: return 32'hFFFF_FFFE;  8: return 32'h4000_0000;
            9: return 32'h0001_0000; 10: return 32'hFFFF_0000; default: return 32'h7FFF_FFFE;
        endcase
    endfunction
    task automatic pick_operands();
        int c;
        c = $urandom_range(0, 99);
        R_SG = $urandom;
        if (c < 25) begin                       // signed, random magnitudes
            R_SG = 1'b1;
            R_A = $urandom >> $urandom_range(0, 8);
            R_B = $urandom >> $urandom_range(0, 31);
            if ($urandom_range(0, 1)) R_A = -R_A;
            if ($urandom_range(0, 1)) R_B = -R_B;
        end else if (c < 47) begin              // unsigned, dividend < 2^31 (value checked)
            R_SG = 1'b0;
            R_A = $urandom >> $urandom_range(1, 8);
            R_B = $urandom >> $urandom_range(0, 31);
        end else if (c < 55) begin              // unsigned, dividend >= 2^31 (timing only)
            R_SG = 1'b0;
            R_A = $urandom | 32'h8000_0000;
            R_B = $urandom >> $urandom_range(0, 31);
        end else if (c < 67) begin              // small values
            R_A = $urandom_range(0, 600) - 300;
            R_B = $urandom_range(0, 40) - 20;
            if (!R_SG) begin R_A = R_A & 32'h7FFF_FFFF; R_B = $urandom_range(1, 40); end
        end else if (c < 79) begin              // corner values
            R_A = corner();
            R_B = corner();
        end else if (c < 87) begin              // divide by zero
            R_A = ($urandom_range(0, 3) == 0) ? corner() : $urandom;
            R_B = 32'd0;
        end else if (c < 92) begin              // zero dividend
            R_A = 32'd0;
            R_B = ($urandom_range(0, 1)) ? corner() : $urandom;
        end else begin                          // exact multiples / close values
            R_B = $urandom_range(1, 70000);
            R_A = R_B * $urandom_range(0, 30000) + $urandom_range(0, 2) - 1;
            if (R_SG && $urandom_range(0, 1)) R_A = -R_A;
            if (R_SG && $urandom_range(0, 1)) R_B = -R_B;
            if (!R_SG) R_A = R_A & 32'h7FFF_FFFF;
        end
    endtask

    // ---------------- model-driven random phase ----------------
    int ph, k, rst_left;
    logic dropped;
    logic st_n, an_n, sg_n, rst_n_val;
    logic [31:0] a_n, b_n;

    initial begin
        rst = 1'b1; start_i = 1'b1; annul_i = 1'b0; signed_div_i = 1'b1;
        opdata1_i = 32'd77; opdata2_i = 32'd5;

        // ---- initial reset over 3 rising edges with start_i = 1 (must be ignored)
        repeat (3) @(posedge clk);
        #2 rst = 1'b0;
        // start_i still 1: first operation starts on the first edge after reset
        op_full(1'b0, 32'd100, 32'd7, 3);                 // {2, 14}
        idle(2);
        // ---- sign combinations (signs follow the inputs; operands stable)
        op_full(1'b1, -32'sd100, 32'd7, 1);               // q=-14 r=-2
        op_full(1'b1, 32'd100, -32'sd7, 0);               // q=-14 r=2   (back-to-back)
        op_full(1'b1, -32'sd100, -32'sd7, 2);             // q=14  r=-2
        op_full(1'b1, 32'd100, 32'd7, 0);
        op_full(1'b1, -32'sd21, 32'd7, 0);                // r = 0
        op_full(1'b1, -32'sd3, 32'd5, 0);                 // q = 0, r = -3
        op_full(1'b0, 32'h7FFF_FF9C, 32'hFFFF_FFF9, 1);   // unsigned, divisor > dividend
        op_full(1'b0, 32'h0000_0064, 32'hFFFF_FFF9, 0);
        op_full(1'b1, 32'h0000_0064, 32'hFFFF_FFF9, 0);   // same bits, signed
        idle(1);
        // ---- divide by zero: ready on E2, result 0
        op_full(1'b0, 32'd100, 32'd0, 2);
        op_full(1'b1, -32'sd5, 32'd0, 0);
        op_full(1'b1, 32'd0, 32'd0, 1);
        op_full(1'b0, 32'hFFFF_FFFF, 32'd0, 0);
        op_full(1'b1, 32'h8000_0000, 32'd0, 3);
        idle(3);
        // ---- zero dividend
        op_full(1'b0, 32'd0, 32'd5, 0);
        op_full(1'b1, 32'd0, -32'sd5, 0);
        op_full(1'b1, 32'd0, 32'h8000_0000, 0);
        // ---- extreme values
        op_full(1'b1, 32'h8000_0000, 32'hFFFF_FFFF, 1);   // result don't care (see ref), ready timing checked
        op_full(1'b1, 32'h8000_0000, 32'h0000_0001, 0);
        op_full(1'b0, 32'h8000_0000, 32'h0000_0001, 0);
        op_full(1'b1, 32'h7FFF_FFFF, 32'h8000_0000, 0);   // q=0 r=0x7FFFFFFF
        op_full(1'b1, 32'hFFFF_FFFF, 32'h8000_0000, 0);   // q=0 r=-1
        op_full(1'b1, 32'h8000_0001, 32'h8000_0000, 0);   // q=0 r=0x80000001
        op_full(1'b1, 32'h8000_0001, 32'hFFFF_FFFF, 0);   // q=0x7FFFFFFF r=0
        op_full(1'b1, 32'h7FFF_FFFF, 32'hFFFF_FFFF, 0);   // q=0x80000001 r=0
        op_full(1'b1, 32'h7FFF_FFFF, 32'h0000_0001, 0);
        op_full(1'b0, 32'h7FFF_FFFF, 32'h0000_0001, 0);
        op_full(1'b0, 32'h7FFF_FFFF, 32'hFFFF_FFFF, 0);
        op_full(1'b0, 32'h7FFF_FFFF, 32'h8000_0000, 0);
        op_full(1'b0, 32'h7FFF_FFFF, 32'h0000_0002, 0);
        op_full(1'b0, 32'h1234_5678, 32'h1234_5678, 0);   // q=1
        op_full(1'b1, 32'h0000_0001, 32'hFFFF_FFFF, 0);   // q=-1
        op_full(1'b1, 32'hFFFF_FFFF, 32'h0000_0001, 0);   // q=-1 r=0
        op_full(1'b1, 32'hFFFF_FFFF, 32'h0000_0002, 0);   // q=0  r=-1
        op_full(1'b1, 32'h7FFF_FFFF, 32'h7FFF_FFFF, 0);
        op_full(1'b1, 32'h8000_0001, 32'h7FFF_FFFF, 0);   // q=-1 r=0
        op_full(1'b0, 32'h7654_3210, 32'h0000_0003, 0);
        idle(2);

        // ---- start_i dropped on the result edge: result discarded
        op_drop(1'b0, 32'd1000, 32'd7, 34);
        op_full(1'b0, 32'd1000, 32'd7, 1);                // restart right after
        op_drop(1'b1, -32'sd1000, 32'd0, 2);              // divide-by-zero, dropped on E2
        op_drop(1'b1, 32'd1000, 32'd9, 34, 1'b1);         // dropped on result edge together with annul_i
        // ---- start_i dropped early and kept low through the result edge
        op_drop(1'b0, 32'd5000, 32'd3, 1);
        op_drop(1'b1, -32'sd5000, 32'd3, 17);
        op_drop(1'b1, 32'd5000, -32'sd3, 33);
        op_drop(1'b0, 32'd77, 32'd0, 1);                  // divide-by-zero, dropped on E1
        idle(1);
        // ---- start_i held high long after ready: result holds, no new operation
        op_full(1'b1, -32'sd123456789, 32'd1000, 60);
        op_full(1'b0, 32'd5, 32'd0, 45);
        // ---- annul_i mid-calculation
        op_annul(1'b0, 32'd999, 32'd10, 1, 1'b1);         // annul on E1, start kept -> restart next edge
        op_full(1'b0, 32'd999, 32'd10, 0);
        op_annul(1'b1, -32'sd999, 32'd10, 16, 1'b0);      // annul with start dropped
        idle(2);
        op_annul(1'b1, 32'd31415, -32'sd27, 33, 1'b1);    // annul on E33 (last calc edge)
        op_full(1'b1, 32'd31415, -32'sd27, 1);
        op_annul(1'b0, 32'd31415, 32'd27, 32, 1'b0);
        op_annul(1'b0, 32'd8, 32'd2, 5, 1'b1);            // annul twice in a row (restarted op annulled)
        op_annul(1'b0, 32'd8, 32'd2, 3, 1'b1);
        op_full(1'b0, 32'd8, 32'd2, 0, 1'b1);             // annul together with the dropping edge
        cyc_rnd(1'b0, 1'b1);                               // annul while idle
        cyc_rnd(1'b0, 1'b1);
        idle(2);

        // ---- synchronous reset in the middle of operations
        op_reset(1'b0, 32'd4321, 32'd12, 10, 1, 1'b1);    // reset at E10; start kept -> restart after release
        op_full(1'b0, 32'd4321, 32'd12, 1);
        op_reset(1'b1, -32'sd4321, 32'd12, 34, 2, 1'b0);  // reset on the result edge
        op_reset(1'b0, 32'd4321, 32'd0, 1, 1, 1'b0);      // reset during divide-by-zero wait
        op_reset(1'b0, 32'd4321, 32'd0, 2, 1, 1'b1);
        op_full(1'b0, 32'd4321, 32'd0, 0);
        // reset while the result is held
        repeat (35) cyc(1'b1, 1'b0, 1'b0, 32'd600, 32'd7);
        repeat (3)  cyc_rnd(1'b1, 1'b0);
        #2 rst = 1'b1;
        cyc_rnd(1'b1, 1'b0);
        #3 rst = 1'b0;
        op_full(1'b0, 32'd601, 32'd7, 0);                  // start held -> new op right after reset
        // rst pulse between two rising edges must be ignored (synchronous reset)
        repeat (35) cyc(1'b1, 1'b0, 1'b1, -32'sd601, 32'd7);
        cyc_rnd(1'b1, 1'b0);
        #2 rst = 1'b1;
        #5 rst = 1'b0;
        repeat (2) cyc_rnd(1'b1, 1'b0);
        cyc_rnd(1'b0, 1'b0);
        idle(2);

        // ---------------- random phase (stimulus follows a model of the spec) ----------------
        #2 rst = 1'b1;
        cyc_rnd(1'b0, 1'b0);
        #2 rst = 1'b0;
        ph = P_IDLE; k = 0; dropped = 1'b0; rst_left = 0;
        R_SG = 1'b0; R_A = 32'd0; R_B = 32'd1;
        repeat (14000) begin
            // reset decision for the coming edge
            if (rst_left == 0 && $urandom_range(0, 299) == 0) rst_left = $urandom_range(1, 3);
            rst_n_val = (rst_left > 0);
            if (rst_left > 0) rst_left--;
            // inputs for the coming edge
            st_n = 1'b0; an_n = 1'b0; sg_n = $urandom; a_n = $urandom; b_n = $urandom;
            if (rst_n_val) begin
                st_n = $urandom; an_n = $urandom;
            end else begin
                case (ph)
                    P_IDLE: begin
                        st_n = ($urandom_range(0, 1) == 0);
                        an_n = st_n ? 1'b0 : ($urandom_range(0, 5) == 0);
                        if (st_n) begin
                            pick_operands();
                            sg_n = R_SG; a_n = R_A; b_n = R_B;
                        end
                    end
                    P_ZERO: begin
                        sg_n = R_SG; a_n = R_A; b_n = R_B;
                        if (dropped) st_n = 1'b0;
                        else if (k + 1 == 1) st_n = ($urandom_range(0, 19) != 0);
                        else st_n = ($urandom_range(0, 7) != 0);
                        if (!st_n && !dropped) begin sg_n = $urandom; a_n = $urandom; end
                    end
                    P_CALC: begin
                        if (dropped) begin
                            st_n = 1'b0;
                            an_n = ($urandom_range(0, 99) == 0);
                        end else begin
                            sg_n = R_SG; a_n = R_A; b_n = R_B;
                            if (k + 1 <= 33) begin
                                st_n = ($urandom_range(0, 299) != 0);
                                an_n = ($urandom_range(0, 199) == 0);
                            end else begin
                                st_n = ($urandom_range(0, 7) != 0);
                                an_n = st_n ? 1'b0 : $urandom_range(0, 1);
                            end
                        end
                    end
                    default: begin // P_DONE
                        st_n = ($urandom_range(0, 4) != 0);
                        an_n = st_n ? 1'b0 : ($urandom_range(0, 2) == 0);
                        if ($urandom_range(0, 1)) begin sg_n = R_SG; a_n = R_A; b_n = R_B; end
                    end
                endcase
            end
            if (rst !== rst_n_val) begin
                #($urandom_range(1, 4)) rst = rst_n_val;          // reset changes mid-phase
            end
            cyc(st_n, an_n, sg_n, a_n, b_n);
            // model update for the edge that just happened
            if (rst_n_val) begin
                ph = P_IDLE;
            end else begin
                case (ph)
                    P_IDLE: if (st_n && !an_n) begin
                                ph = (b_n == 32'd0) ? P_ZERO : P_CALC; k = 0; dropped = 1'b0;
                            end
                    P_ZERO: begin
                                k++;
                                if (!st_n) dropped = 1'b1;
                                if (k == 2) ph = st_n ? P_DONE : P_IDLE;
                            end
                    P_CALC: if (an_n) ph = P_IDLE;
                            else begin
                                k++;
                                if (!st_n) dropped = 1'b1;
                                if (k == 34) ph = st_n ? P_DONE : P_IDLE;
                            end
                    default: if (!st_n) ph = P_IDLE;
                endcase
            end
        end
        cyc_rnd(1'b0, 1'b0);
        idle(3);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, samples = 0;
    int errors_result = 0, errortime_result = 0, errors_ready = 0, errortime_ready = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // edges at 5, 10, 15, ... (rising at 5, 15, 25, ...)

    logic        rst;
    logic        signed_div_i;
    logic [31:0] opdata1_i;
    logic [31:0] opdata2_i;
    logic        start_i;
    logic        annul_i;
    logic [63:0] result_o_ref, result_o_dut;
    logic        ready_o_ref, ready_o_dut;

    tb_stim stim1 (
        .clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i));

    RefModule good1 (
        .clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
        .result_o(result_o_ref), .ready_o(ready_o_ref));

    TopModule top_module1 (
        .clk(clk), .rst(rst), .signed_div_i(signed_div_i), .opdata1_i(opdata1_i),
        .opdata2_i(opdata2_i), .start_i(start_i), .annul_i(annul_i),
        .result_o(result_o_dut), .ready_o(ready_o_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            logic bad;
            samples++;
            bad = 1'b0;
            if (result_o_ref !== (result_o_ref ^ result_o_dut ^ result_o_ref)) begin
                if (errors_result == 0) errortime_result = $time;
                errors_result++;
                bad = 1'b1;
            end
            if (ready_o_ref !== (ready_o_ref ^ ready_o_dut ^ ready_o_ref)) begin
                if (errors_ready == 0) errortime_ready = $time;
                errors_ready++;
                bad = 1'b1;
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_result) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "result_o", errors_result, errortime_result);
        else $display("Hint: Output '%s' has no mismatches.", "result_o");
        if (errors_ready) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "ready_o", errors_ready, errortime_ready);
        else $display("Hint: Output '%s' has no mismatches.", "ready_o");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #2000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
