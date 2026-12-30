`timescale 1 ps/1 ps

// Testbench for the LCM/GCD unit (transaction level).
// The number of cycles per reduction step is not specified, so latency is not compared cycle by cycle.
// For every request (vld_in pulsed for one cycle with A, B in 1..255, A/B held until both units have answered):
//   - the reference and the design must each raise vld_out exactly once, for exactly one cycle, within 2000 cycles;
//   - at the design's vld_out pulse, lcm_out and mcd_out must equal the reference's values (= lcm, gcd).
// vld_out must also stay 0 when no result is due (checked every cycle, also after resets once a rising edge in
// reset has passed). The next request is issued 2..4 cycles after both answers.
// Reset (active low, sync/async not specified): held across rising edges; also applied in mid computation.
// Operand 0 is never used (the subtractive GCD of the specification is undefined for it).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n, vld_in;
    logic [7:0] A, B;
    wire [15:0] lcm_out_ref, lcm_out_dut;
    wire [7:0]  mcd_out_ref, mcd_out_dut;
    wire        vld_out_ref, vld_out_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
        .lcm_out(lcm_out_ref), .mcd_out(mcd_out_ref), .vld_out(vld_out_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
        .lcm_out(lcm_out_dut), .mcd_out(mcd_out_dut), .vld_out(vld_out_dut));

    int errors = 0, samples = 0;
    int e_val = 0, e_vld = 0, t_val = 0, t_vld = 0;
    bit busy = 0;              // a request is outstanding
    bit chk_en = 0;
    int ref_pulses, dut_pulses;
    logic [15:0] exp_lcm; logic [7:0] exp_gcd;
    logic [15:0] got_lcm; logic [7:0] got_gcd;
    bit prev_ref, prev_dut;
    int ref_len, dut_len;      // current pulse lengths

    // per-cycle monitor, 1 ps before the falling edge
    initial begin
        #9;
        forever begin
            if (chk_en) begin
                // pulse bookkeeping
                if (vld_out_ref === 1'b1) begin
                    if (!prev_ref) begin ref_pulses++; exp_lcm = lcm_out_ref; exp_gcd = mcd_out_ref; ref_len = 0; end
                    ref_len++;
                end
                if (vld_out_dut === 1'b1) begin
                    if (!prev_dut) begin dut_pulses++; got_lcm = lcm_out_dut; got_gcd = mcd_out_dut; dut_len = 0; end
                    dut_len++;
                    if (dut_len == 2) begin   // pulse longer than one cycle
                        errors++; samples++; if (e_vld == 0) t_vld = $time; e_vld++;
                    end
                end else if (vld_out_dut !== 1'b0) begin
                    errors++; samples++; if (e_vld == 0) t_vld = $time; e_vld++;
                end
                if (!busy && vld_out_dut === 1'b1 && !prev_dut) begin   // spurious pulse
                    errors++; samples++; if (e_vld == 0) t_vld = $time; e_vld++;
                end
                prev_ref = (vld_out_ref === 1'b1);
                prev_dut = (vld_out_dut === 1'b1);
            end
            #10;
        end
    end

    task automatic request(input logic [7:0] a, input logic [7:0] b);
        int c;
        @(negedge clk);
        A = a; B = b; vld_in = 1;
        ref_pulses = 0; dut_pulses = 0; busy = 1;
        @(negedge clk);
        vld_in = 0;
        c = 0;
        while ((ref_pulses == 0 || dut_pulses == 0) && c < 2000) begin @(negedge clk); c++; end
        repeat (2) @(negedge clk);       // let a too-long pulse show up
        samples++;
        if (ref_pulses != 1 || dut_pulses != 1 || got_lcm !== exp_lcm || got_gcd !== exp_gcd) begin
            errors++;
            if (e_val == 0) begin
                t_val = $time;
                $display("Hint: A=%0d B=%0d: expected lcm=%0d gcd=%0d; design pulses=%0d lcm=%0d gcd=%0d",
                         a, b, exp_lcm, exp_gcd, dut_pulses, got_lcm, got_gcd);
            end
            e_val++;
        end
        busy = 0;
        A = $urandom; B = $urandom;
        repeat ($urandom_range(0, 2)) @(negedge clk);
    endtask

    task automatic do_reset(input int cyc);
        rst_n = 0; chk_en = 0; busy = 0; vld_in = 0;
        @(posedge clk); #1;
        prev_ref = 0; prev_dut = 0; chk_en = 1;
        repeat (cyc) @(negedge clk);
        #3 rst_n = 1;
    endtask

    function automatic [7:0] nz(input [7:0] v);
        nz = (v == 8'd0) ? 8'd1 : v;
    endfunction

    initial begin : stimulus
        rst_n = 0; vld_in = 0; A = 0; B = 0;
        do_reset(2);
        @(negedge clk);
        request(12, 18); request(18, 12); request(7, 7); request(1, 1); request(255, 1); request(1, 255);
        request(255, 254); request(128, 64); request(17, 13); request(200, 150); request(255, 255);
        request(240, 180); request(2, 255);
        repeat (250) begin
            case ($urandom_range(0, 4))
                0: request(nz($urandom), nz($urandom));
                1: begin logic [7:0] g; g = $urandom_range(1, 20); request(nz(g * $urandom_range(1, 12)), nz(g * $urandom_range(1, 12))); end
                2: request(nz($urandom_range(1, 15)), nz($urandom));
                3: begin logic [7:0] v; v = nz($urandom); request(v, v); end
                default: request(nz($urandom), nz($urandom_range(1, 15)));
            endcase
            if ($urandom_range(0, 30) == 0) begin
                // reset in the middle of a computation
                @(negedge clk); A = 8'd250; B = 8'd3; vld_in = 1;
                @(negedge clk); vld_in = 0;
                repeat ($urandom_range(1, 20)) @(negedge clk);
                do_reset($urandom_range(1, 2));
                repeat (300) @(negedge clk);      // no result may appear after the reset
            end
        end
        repeat (5) @(negedge clk);
        if (e_val) $display("Hint: %0d requests with a wrong/missing result (first at time %0d).", e_val, t_val);
        else $display("Hint: all results correct.");
        if (e_vld) $display("Hint: %0d vld_out protocol errors (pulse longer than one cycle / spurious / X), first at time %0d.", e_vld, t_vld);
        else $display("Hint: vld_out protocol has no errors.");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
        $finish;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
