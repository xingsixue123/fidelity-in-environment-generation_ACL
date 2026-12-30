// Testbench for the traffic light controller with pedestrian request (async active-low reset).
// pass_request is chosen with knowledge of the REFERENCE outputs only (never the DUT's): it is never asserted at the
// edge where the counter shows 1 in the red or green phase (the reload edges, where the prompt does not define an
// unambiguous behaviour for a simultaneous request); everywhere else it is random / targeted.
module tb;
    reg clk = 0;
    always #50 clk = ~clk;

    reg        rst_n;
    reg        pass_request;       // what the DUT/reference see (filtered, see below)
    reg        want;               // what the stimulus asks for
    wire [7:0] clock_ref, clock_dut;
    wire       red_ref, yellow_ref, green_ref, red_dut, yellow_dut, green_dut;

    RefModule ref_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_ref),
                     .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule dut_i (.clk(clk), .rst_n(rst_n), .pass_request(pass_request), .clock(clock_dut),
                     .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    localparam W = 11;
    integer errors  = 0;
    integer samples = 0;

    function automatic bit differs(input [W-1:0] r, input [W-1:0] d, input [W-1:0] care);
        integer i;
        begin
            differs = 0;
            for (i = 0; i < W; i = i + 1)
                if (care[i] && r[i] !== 1'bx && r[i] !== d[i]) differs = 1;
        end
    endfunction

    task automatic check;
        begin
            samples = samples + 1;
            if (differs({clock_ref, red_ref, yellow_ref, green_ref}, {clock_dut, red_dut, yellow_dut, green_dut}, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b pass=%b clock ref=%0d dut=%0d RYG ref=%b%b%b dut=%b%b%b",
                             $time, rst_n, pass_request, clock_ref, clock_dut,
                             red_ref, yellow_ref, green_ref, red_dut, yellow_dut, green_dut);
            end
        end
    endtask

    // samples per cycle (posedge at 50+100k): posedge-10, posedge+20, negedge+20
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end

    // inputs change at posedge+10; asynchronous reset events at posedge+40 (call right after cyc)
    task automatic cyc;     begin @(posedge clk); #10; end endtask
    task automatic rst_on;  begin #30 rst_n = 0; end endtask
    task automatic rst_off; begin #30 rst_n = 1; end endtask

    // pass_request = want, except at the edges where the reference counter shows 1 in the red / green phase.
    // Evaluated at posedge+15 from the reference's (settled, pre-next-edge) outputs.
    initial pass_request = 0;
    always @(posedge clk) begin
        #15;
        pass_request = want && !(clock_ref === 8'd1 && (red_ref === 1'b1 || green_ref === 1'b1));
    end

    // wait one clock, then ask for v at the next edge
    task automatic cycp(input bit v);
        begin cyc; want = v; end
    endtask

    // advance (request low) until the reference shows the given counter value / lights
    task automatic goto(input [7:0] c, input bit r, input bit y, input bit g);
        integer guard;
        begin
            guard = 0;
            while (!(clock_ref === c && red_ref === r && yellow_ref === y && green_ref === g) && guard < 400) begin
                cycp(0); guard = guard + 1;
            end
        end
    endtask

    // single-cycle (or n-cycle) request when the reference shows counter value c in the green phase
    task automatic req_green(input [7:0] c, input integer n);
        integer q;
        begin
            goto(c, 0, 0, 1);
            for (q = 0; q < n; q = q + 1) begin want = 1; cyc; end   // first edge sees counter value c
            want = 0;
        end
    endtask

    // asynchronous reset applied when the reference shows the given state; held for n edges (n=0: pulse spanning no edge)
    task automatic reset_at(input [7:0] c, input bit r, input bit y, input bit g, input integer n);
        begin
            goto(c, r, y, g);
            want = $urandom;
            rst_on;
            if (n == 0) begin #20 rst_n = 1; end
            else begin repeat (n) cyc; rst_off; end
        end
    endtask

    integer k, n, run, pp;
    initial begin
        rst_n = 1; want = 0;
        #5 rst_n = 0;
        want = 1;                       // no effect during reset
        repeat (3) cyc;
        want = 0;
        rst_off;                                // release between edges
        // three full uninterrupted cycles (75 cycles each) without requests
        repeat (240) cyc;
        // targeted single-cycle requests in the green phase at many remaining-time values
        req_green(8'd60, 1);
        goto(8'd1, 0, 1, 0);                    // let the shortened green finish and pass through yellow
        req_green(8'd59, 1);
        goto(8'd3, 0, 1, 0);
        req_green(8'd30, 1);
        goto(8'd1, 0, 1, 0);
        req_green(8'd12, 1);
        goto(8'd1, 0, 1, 0);
        req_green(8'd11, 1);
        goto(8'd1, 0, 1, 0);
        req_green(8'd10, 1);
        goto(8'd1, 0, 1, 0);
        req_green(8'd9, 1);
        goto(8'd1, 0, 1, 0);
        req_green(8'd5, 1);
        goto(8'd1, 0, 1, 0);
        req_green(8'd3, 1);
        goto(8'd1, 0, 1, 0);
        req_green(8'd2, 1);
        goto(8'd1, 0, 1, 0);
        req_green(8'd45, 3);                    // held for three cycles
        goto(8'd1, 0, 1, 0);
        req_green(8'd14, 6);                    // held across the 11 -> 10 -> 9 boundary
        goto(8'd1, 0, 1, 0);
        req_green(8'd60, 70);                   // held through the whole green phase (except the excluded edge) and beyond
        goto(8'd3, 1, 0, 0);
        // requests in the red and yellow phases are ignored
        goto(8'd7, 1, 0, 0);  cycp(1); cycp(1); cycp(0);
        goto(8'd3, 0, 1, 0);  cycp(1); cycp(1); cycp(0);
        goto(8'd5, 0, 1, 0);  cycp(1); cycp(0);
        goto(8'd4, 1, 0, 0);  cycp(1); cycp(0);
        goto(8'd60, 0, 0, 1); cycp(0);
        // request held high for many cycles from the start of red through yellow of the next round
        goto(8'd10, 1, 0, 0); cycp(1);
        repeat (200) cycp(1);
        cycp(0);
        // asynchronous resets at many phases (lights and clock must go to off / 10 at once)
        reset_at(8'd10, 1, 0, 0, 2);
        repeat (3) cyc;
        reset_at(8'd5, 1, 0, 0, 0);
        repeat (6) cyc;
        reset_at(8'd1, 1, 0, 0, 1);            // last red cycle (p_green about to rise)
        repeat (2) cyc;
        reset_at(8'd2, 1, 0, 0, 3);
        reset_at(8'd60, 0, 0, 1, 1);
        repeat (4) cyc;
        reset_at(8'd30, 0, 0, 1, 0);
        repeat (5) cyc;
        reset_at(8'd3, 0, 0, 1, 2);             // state about to leave green
        repeat (2) cyc;
        reset_at(8'd2, 0, 0, 1, 0);
        repeat (3) cyc;
        reset_at(8'd1, 0, 0, 1, 1);             // last green cycle (p_yellow already set)
        repeat (7) cyc;
        reset_at(8'd5, 0, 1, 0, 2);
        repeat (2) cyc;
        reset_at(8'd1, 0, 1, 0, 0);             // last yellow cycle
        repeat (7) cyc;
        reset_at(8'd3, 0, 1, 0, 1);
        // reset during the post-release dead cycles (clock 9, 8, lights off)
        repeat (2) cyc; rst_on; #20 rst_n = 1;
        cyc; rst_on; cyc; rst_off;
        cyc; cyc; rst_on; #20 rst_n = 1;
        repeat (3) cyc; rst_on; #20 rst_n = 1;
        repeat (30) cyc;
        // random traffic: various request densities, with random resets
        for (run = 0; run < 12; run = run + 1) begin
            pp = (run % 4 == 0) ? 2 : (run % 4 == 1) ? 8 : (run % 4 == 2) ? 25 : 60;
            for (k = 0; k < 160; k = k + 1) begin
                cycp(($urandom % pp) == 0);
                if ($urandom % 150 == 0) begin
                    rst_on; repeat ($urandom % 4) cyc; rst_off; cyc;
                end
            end
        end
        want = 0;
        repeat (100) cyc;
        $finish;
    end

    final begin
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
