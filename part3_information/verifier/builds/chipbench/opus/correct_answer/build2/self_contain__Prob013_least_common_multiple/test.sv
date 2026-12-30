`timescale 1 ps/1 ps

// Transaction-level check (the latency depends on the algorithm and is not checked):
//  * a request is a single-cycle vld_in pulse, issued only when both RefModule and TopModule have
//    answered the previous request (plus at least one idle cycle); A/B are held stable from the
//    request until both have answered; A and B are never 0.
//  * TopModule must answer every request with exactly one vld_out pulse that is exactly one cycle
//    wide, after the clock edge that samples vld_in, within WINDOW cycles; lcm_out/mcd_out are
//    compared with RefModule's result in the vld_out cycle only.
//  * vld_out must be 0 at all other times (except from a reset assertion until the first posedge
//    inside reset). The reset type is not specified: reset is asserted right after a negedge, held
//    for >= 2 posedges and released at a negedge; a reset cancels the outstanding request.
// The monitor samples 1 ps before every posedge.
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    localparam int WINDOW = 70000;

    logic        rst_n, vld_in;
    logic [7:0]  A, B;
    wire  [15:0] lcm_ref, lcm_dut;
    wire  [7:0]  mcd_ref, mcd_dut;
    wire         vld_ref, vld_dut;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(lcm_ref), .mcd_out(mcd_ref), .vld_out(vld_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .A(A), .B(B), .vld_in(vld_in),
                     .lcm_out(lcm_dut), .mcd_out(mcd_dut), .vld_out(vld_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_vld_out = 0, errt_vld_out = 0;
    int err_lcm_out = 0, errt_lcm_out = 0;
    int err_mcd_out = 0, errt_mcd_out = 0;
    int requests = 0;

    logic        chk_en = 1'b0;
    logic        pend_ref = 1'b0, pend_dut = 1'b0;   // request outstanding
    logic        got_ref = 1'b0, got_dut = 1'b0;     // answer captured, not yet compared
    logic [15:0] cap_lcm_ref, cap_lcm_dut;
    logic [7:0]  cap_mcd_ref, cap_mcd_dut;
    int          wait_cyc = 0;
    logic        timed_out = 1'b0;

    task automatic err_vld();
        if (errors == 0) errortime = $time;
        errors++;
        if (err_vld_out == 0) errt_vld_out = $time;
        err_vld_out++;
    endtask

    // a request is sampled at this posedge
    always @(posedge clk) begin
        if (rst_n === 1'b1 && vld_in === 1'b1) begin
            pend_ref <= 1'b1; pend_dut <= 1'b1; wait_cyc <= 0;
        end
    end

    task automatic monitor();
        logic bad;
        samples++;
        // reference
        if (vld_ref === 1'b1 && pend_ref) begin
            pend_ref = 1'b0; got_ref = 1'b1; cap_lcm_ref = lcm_ref; cap_mcd_ref = mcd_ref;
        end
        // DUT
        if (vld_dut === 1'b1) begin
            if (pend_dut) begin
                pend_dut = 1'b0; got_dut = 1'b1; cap_lcm_dut = lcm_dut; cap_mcd_dut = mcd_dut;
            end else begin
                err_vld();          // pulse without outstanding request / pulse wider than one cycle
            end
        end else if (vld_dut !== 1'b0) begin
            err_vld();              // X/Z on vld_out
        end
        if (got_ref && got_dut) begin
            bad = 1'b0;
            if (cap_lcm_dut !== cap_lcm_ref) begin
                bad = 1'b1; if (err_lcm_out == 0) errt_lcm_out = $time; err_lcm_out++;
            end
            if (cap_mcd_dut !== cap_mcd_ref) begin
                bad = 1'b1; if (err_mcd_out == 0) errt_mcd_out = $time; err_mcd_out++;
            end
            if (bad) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
            got_ref = 1'b0; got_dut = 1'b0;
        end
        if (pend_dut) begin
            wait_cyc++;
            if (wait_cyc > WINDOW) begin
                err_vld();          // no answer within the window
                timed_out = 1'b1;
            end
        end
    endtask

    initial begin
        #4;
        forever begin if (chk_en) monitor(); #10; end
    end

    // reset-type-agnostic reset, called right after a negedge
    task automatic do_reset(input int nedges);
        rst_n = 1'b0; chk_en = 1'b0; vld_in = 1'b0;
        pend_ref = 1'b0; pend_dut = 1'b0; got_ref = 1'b0; got_dut = 1'b0;
        @(posedge clk); #1 chk_en = 1'b1;
        repeat (nedges - 1) @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;
    endtask

    task automatic finish_now();
        #1 $finish;
    endtask

    // one request; waits until both answered, then 1 + gap idle cycles (A/B random while idle)
    task automatic req(input logic [7:0] a, input logic [7:0] b, input int gap);
        A = a; B = b; vld_in = 1'b1;
        @(negedge clk);
        vld_in = 1'b0;
        requests++;
        while ((pend_ref || pend_dut || got_ref || got_dut) && !timed_out) @(negedge clk);
        if (timed_out) finish_now();
        @(negedge clk);                          // at least one idle cycle after the answer
        repeat (gap) begin
            if ($urandom_range(0, 1)) begin A = 8'($urandom); B = 8'($urandom); end
            @(negedge clk);
        end
    endtask

    function automatic logic [7:0] nz8();
        logic [7:0] v;
        v = 8'($urandom);
        return (v == 8'd0) ? 8'd1 : v;
    endfunction

    function automatic logic [7:0] nz_upto(input int m);
        return 8'($urandom_range(1, m));
    endfunction

    int seed = 1313;
    logic [7:0] g, x, y;

    initial begin
        void'($urandom(seed));
        rst_n = 1'b0; vld_in = 1'b0; A = 8'd0; B = 8'd0;
        @(posedge clk); #1 chk_en = 1'b1;
        @(posedge clk);
        @(negedge clk);
        rst_n = 1'b1;
        repeat (3) @(negedge clk);              // idle: no pulse expected

        // corner cases
        req(8'd1, 8'd1, 0);     req(8'd1, 8'd255, 0);   req(8'd255, 8'd1, 1);
        req(8'd255, 8'd255, 0); req(8'd255, 8'd254, 2); req(8'd254, 8'd255, 0);
        req(8'd2, 8'd2, 0);     req(8'd128, 8'd64, 0);  req(8'd64, 8'd128, 3);
        req(8'd12, 8'd18, 0);   req(8'd18, 8'd12, 0);   req(8'd7, 8'd13, 0);
        req(8'd240, 8'd180, 0); req(8'd100, 8'd75, 1);  req(8'd2, 8'd255, 0);
        req(8'd255, 8'd2, 0);   req(8'd128, 8'd255, 0); req(8'd192, 8'd128, 0);
        req(8'd1, 8'd2, 0);     req(8'd2, 8'd1, 0);     req(8'd17, 8'd17, 0);
        req(8'd251, 8'd241, 0); req(8'd128, 8'd128, 0); req(8'd96, 8'd36, 0);
        req(8'd3, 8'd9, 0);     req(8'd9, 8'd3, 5);     req(8'd200, 8'd1, 0);

        // random
        repeat (150) req(nz8(), nz8(), $urandom_range(0, 3));
        repeat (80)  req(nz_upto(16), nz_upto(16), $urandom_range(0, 2));
        repeat (80) begin                        // common factors
            g = nz_upto(15);
            x = nz_upto(255 / g); y = nz_upto(255 / g);
            req(g * x, g * y, $urandom_range(0, 2));
        end

        // resets during a computation (long and short ones)
        A = 8'd255; B = 8'd1; vld_in = 1'b1; @(negedge clk); vld_in = 1'b0;
        repeat (20) @(negedge clk);
        do_reset(2);
        repeat (2) @(negedge clk);
        req(8'd36, 8'd48, 0);
        A = 8'd200; B = 8'd3; vld_in = 1'b1; @(negedge clk); vld_in = 1'b0;
        do_reset(3);                             // reset right after the request
        req(8'd250, 8'd100, 0);
        A = 8'd5; B = 8'd5; vld_in = 1'b1; @(negedge clk); vld_in = 1'b0;
        @(negedge clk);
        do_reset(2);
        repeat (300) @(negedge clk);             // no stale answer may appear
        req(8'd77, 8'd91, 0);
        A = 8'd254; B = 8'd255; vld_in = 1'b1; @(negedge clk); vld_in = 1'b0;
        repeat (100) @(negedge clk);
        do_reset(2);
        req(8'd1, 8'd1, 0);
        repeat (60) req(nz8(), nz8(), $urandom_range(0, 3));
        repeat (5) @(negedge clk);
        finish_now();
    end

    final begin
        if (err_vld_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "vld_out", err_vld_out, errt_vld_out);
        else $display("Hint: Output '%s' has no mismatches.", "vld_out");
        if (err_lcm_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "lcm_out", err_lcm_out, errt_lcm_out);
        else $display("Hint: Output '%s' has no mismatches.", "lcm_out");
        if (err_mcd_out) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "mcd_out", err_mcd_out, errt_mcd_out);
        else $display("Hint: Output '%s' has no mismatches.", "mcd_out");
        if (timed_out) $display("Hint: TopModule did not answer a request within %0d cycles.", WINDOW);
        $display("Hint: %0d requests.", requests);
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
