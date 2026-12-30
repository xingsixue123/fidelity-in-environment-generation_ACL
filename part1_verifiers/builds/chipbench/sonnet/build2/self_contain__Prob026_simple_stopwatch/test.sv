// Testbench for the simple stopwatch (async active-low reset, pause at minute == 60).
// Cycle layout (P = clk posedge, period 10): reset changes at P+3 (or glitch P+3..P+5), compares at
// P+5, P+8 and P'+2.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    wire [5:0] sec_ref, sec_dut, min_ref, min_dut;

    integer errors  = 0;
    integer samples = 0;
    integer i, j, n, k;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .second(sec_ref), .minute(min_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .second(sec_dut), .minute(min_dut));

    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if ({sec_ref, min_ref} !== {sec_dut, min_dut}) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d tag=%0d rst_n=%b ref %0d:%0d  dut %0d:%0d (minute:second)",
                             $time, tag, rst_n, min_ref, sec_ref, min_dut, sec_dut);
            end
        end
    endtask

    // one clock cycle; entered at P+3, returns at P'+3
    task automatic step(input r);
        begin
            rst_n = r;
            #2 check(1);                    // P+5
            #3 check(2);                    // P+8
            @(posedge clk); #2 check(3);    // P'+2
            #1;
        end
    endtask

    task automatic run(input integer cnt);
        integer q;
        begin for (q = 0; q < cnt; q = q + 1) step(1); end
    endtask

    task automatic glitch;
        begin
            rst_n = 0;
            #2 check(4);
            rst_n = 1;
            #3 check(5);
            @(posedge clk); #2 check(3);
            #1;
        end
    endtask

    initial begin
        rst_n = 1;
        #1 rst_n = 0;
        #1;                                 // t=2 (outputs are only compared from the first clock edge on)
        @(posedge clk); #2 check(3);
        #1;
        step(0); step(0);
        // 1) one complete run up to the pause (3601 edges) and 300 more cycles in the paused state
        run(3601 + 300);
        // reset out of the paused state (held across edges), run a bit, glitch reset from a running state
        step(0); step(0);
        run(75);
        glitch;
        run(10);
        // 2) reset exactly around the second/minute roll-over points (edge counts 55..70, 115..130, 175..190)
        for (k = 0; k < 3; k = k + 1) begin
            for (n = 55 + 60 * k; n <= 70 + 60 * k; n = n + 1) begin
                step(0);
                run(n);
                if (n[0]) glitch;
                run(2);
            end
        end
        // async glitch resets at various counts (both reset styles)
        for (n = 1; n <= 130; n = n + 3) begin
            step(0); run(n);
            glitch;
            run(3);
        end
        // 3) second run: glitch reset at (minute 59, second 60), restart, reach the pause again, glitch while paused
        step(0);
        run(3600);
        glitch;
        run(61);
        step(0); step(0);
        run(3601 + 40);
        glitch;
        run(30);
        // 4) third run: reset one edge before the pause is reached
        step(0);
        run(3600);
        step(0);
        run(3601 + 5);
        // 5) random resets of all kinds
        for (i = 0; i < 4000; i = i + 1) begin
            run(1 + ($urandom % 3));
            if (($urandom % 150) == 0) begin
                n = 1 + ($urandom % 3);
                for (j = 0; j < n; j = j + 1) step(0);
            end
            if (($urandom % 150) == 0) glitch;
        end
        run(40);
        #1 $finish;
    end

    final begin
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
