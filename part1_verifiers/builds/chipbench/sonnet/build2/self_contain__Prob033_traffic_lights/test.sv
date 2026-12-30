// Testbench for the traffic light controller (Prob033).
// Cycle based: edge P, sample A at P+2, drive new inputs at P+3, sample B at P+8.  clock + the three lights are compared in
// every sample (also during reset: lights off, clock = 10, at once because the reset is asynchronous).
// pass_request is only driven high in windows where its effect is defined by the prompt: some light is on and not within the
// last two cycles of a light (the cycles where the light-enable flags are being switched); pass_request is never applied
// while all lights are off.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg        rst_n;
    reg        pass_request;
    wire [7:0] clock_ref, clock_dut;
    wire       red_ref, yellow_ref, green_ref, red_dut, yellow_dut, green_dut;

    integer errors  = 0;
    integer samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                     .clock(clock_ref), .red(red_ref), .yellow(yellow_ref), .green(green_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .pass_request(pass_request),
                     .clock(clock_dut), .red(red_dut), .yellow(yellow_dut), .green(green_dut));

    task check;
        input [255:0] tag;
        begin
            samples = samples + 1;
            if ({clock_ref, red_ref, yellow_ref, green_ref} !== {clock_dut, red_dut, yellow_dut, green_dut}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t (%0s): clock ref=%0d dut=%0d  RYG ref=%b%b%b dut=%b%b%b  (pass_request=%b rst_n=%b)",
                             $time, tag, clock_ref, clock_dut, red_ref, yellow_ref, green_ref, red_dut, yellow_dut, green_dut,
                             pass_request, rst_n);
            end
        end
    endtask

    function allowed_pr;       // looks at the reference outputs at P+3 (= the values seen by the next edge)
        input dummy;
        begin
            allowed_pr = 1'b1;
            if (!(red_ref | yellow_ref | green_ref)) allowed_pr = 1'b0;
            else if (red_ref    && clock_ref <= 8'd2) allowed_pr = 1'b0;
            else if (yellow_ref && clock_ref <= 8'd2) allowed_pr = 1'b0;
            else if (green_ref  && clock_ref <= 8'd1) allowed_pr = 1'b0;
        end
    endfunction

    task cycle;   // at P+3
        begin
            #5 check("B");
            @(posedge clk);
            #2 check("A");
            #1;
        end
    endtask

    task pr_cycle;
        input want;
        begin
            pass_request = want & allowed_pr(1'b0);
            cycle;
        end
    endtask

    task run;
        input integer n;
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) pr_cycle(1'b0);
        end
    endtask

    // advance (pass_request low) until the reference shows the given light with the given clock value (bounded)
    // light: 1 red, 2 yellow, 3 green.  Returns with the outputs of that moment at P+3.
    task wait_for;
        input integer light;
        input integer val;
        integer guard;
        reg hit;
        begin
            guard = 0; hit = 0;
            while (!hit && guard < 400) begin
                hit = (clock_ref == val) && ((light == 1 && red_ref) || (light == 2 && yellow_ref) || (light == 3 && green_ref));
                if (!hit) begin pr_cycle(1'b0); guard = guard + 1; end
            end
            if (!hit) $display("TB note: wait_for(%0d,%0d) did not hit", light, val);
        end
    endtask

    // asynchronous reset pulse missing all edges
    task rst_pulse;
        begin
            pass_request = 0;
            rst_n = 0;
            #1; fork begin #1; check("pulse-asserted"); end join_none
            #3 rst_n = 1;
            #1; fork begin #1; check("pulse-released"); end join_none
            @(posedge clk);
            #2 check("A");
            #1;
        end
    endtask

    task rst_hold;
        input integer n;
        integer i;
        begin
            pass_request = 0;
            rst_n = 0;
            #1; fork begin #1; check("hold-asserted"); end join_none
            for (i = 0; i < n; i = i + 1) cycle;
            rst_n = 1;
            #1; fork begin #1; check("hold-released"); end join_none
        end
    endtask

    task rst_late;     // low across an edge, released at P+8
        begin
            pass_request = 0;
            rst_n = 0;
            #1; fork begin #1; check("late-asserted"); end join_none
            #4 check("late-held");
            rst_n = 1;
            #1; fork begin #1; check("late-released"); end join_none
            @(posedge clk);
            #2 check("A");
            #1;
        end
    endtask

    integer i, j, k, v, n, e;
    initial begin
        rst_n = 1; pass_request = 0;
        #1 rst_n = 0;
        #1; fork begin #1; check("init-reset"); end join_none
        @(posedge clk);
        #2 check("A");
        #1;
        cycle; cycle; cycle;       // reset held across several edges: lights off, clock 10
        rst_n = 1;
        #1; fork begin #1; check("released"); end join_none

        // 1. two and a half undisturbed periods (3 + 75 cycles each), starting with the 3-edge start-up
        run(3 + 75 * 2 + 40);

        // 2. one-cycle pass_request pulse at every displayed green value (60 ... 2)
        for (v = 60; v >= 2; v = v - 1) begin
            wait_for(3, v);
            pr_cycle(1'b1);
            run(3);
        end
        run(80);
        // 3. pass_request held for n cycles starting at several green values
        for (k = 0; k < 40; k = k + 1) begin
            v = 60 - ((k * 7) % 59);
            wait_for(3, v);
            n = 1 + ((k * 5) % 23);
            for (i = 0; i < n; i = i + 1) pr_cycle(1'b1);
            run(2);
        end
        // 4. pass_request during red and yellow phases (no effect), pulses and held
        for (v = 10; v >= 3; v = v - 1) begin
            wait_for(1, v); pr_cycle(1'b1); run(1);
        end
        for (v = 5; v >= 3; v = v - 1) begin
            wait_for(2, v); pr_cycle(1'b1); run(1);
        end
        wait_for(1, 10); for (i = 0; i < 8; i = i + 1) pr_cycle(1'b1);
        wait_for(2, 5);  for (i = 0; i < 3; i = i + 1) pr_cycle(1'b1);
        // held pass_request through a whole red + green + yellow (gated in the unspecified windows)
        wait_for(1, 10); for (i = 0; i < 80; i = i + 1) pr_cycle(1'b1);
        run(80);

        // 5. reset at every phase of the cycle (pulse, hold, late release)
        for (e = 0; e < 80; e = e + 1) begin
            run(e % 79);
            case (e % 3)
                0: rst_pulse;
                1: rst_hold(1 + (e % 4));
                2: rst_late;
            endcase
            run(e % 7);
        end
        run(100);
        // reset immediately again during the start-up phase
        for (e = 0; e < 6; e = e + 1) begin
            run(e % 3);
            rst_pulse;
            run(e);
        end
        run(100);
        // reset during a shortened green, and right after a pass_request
        for (e = 0; e < 10; e = e + 1) begin
            wait_for(3, 30 - e);
            pr_cycle(1'b1);
            run(e);
            if (e % 2) rst_pulse; else rst_late;
            run(90);
        end

        // 6. random pass_request activity
        for (e = 0; e < 4000; e = e + 1) begin
            j = $urandom % 100;
            pr_cycle(j < 8 || (e % 700) < 30);
        end
        for (e = 0; e < 3000; e = e + 1) begin
            pr_cycle(($urandom % 100) < 2);
            if (($urandom % 400) == 0) begin
                case ($urandom % 3) 0: rst_pulse; 1: rst_hold(1 + $urandom % 3); 2: rst_late; endcase
            end
        end
        run(100);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %1d out of %1d samples", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #20000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
