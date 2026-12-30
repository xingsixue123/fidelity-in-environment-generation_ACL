// Testbench for Johnson counter (Prob031).  Cycle based: edge P, sample A at P+2, drive at P+3, sample B at P+8.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    wire [3:0] q_ref, q_dut;

    integer errors  = 0;
    integer samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .Q(q_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .Q(q_dut));

    task check;
        input [255:0] tag;
        begin
            samples = samples + 1;
            if (q_ref !== q_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t (%0s): Q ref=%b dut=%b rst_n=%b", $time, tag, q_ref, q_dut, rst_n);
            end
        end
    endtask

    // One clock cycle: we are at P+3; sample B at P+8, edge, sample A at P'+2, return at P'+3.
    task cycle;
        begin
            #5 check("B");
            @(posedge clk);
            #2 check("A");
            #1;
        end
    endtask

    task cycles;
        input integer n;
        integer i;
        begin
            for (i = 0; i < n; i = i + 1) cycle;
        end
    endtask

    // Asynchronous reset pulse that misses every clock edge: assert at P+3, release at P+7, outputs must be 0 right away.
    task async_pulse;
        begin
            rst_n = 0;
            #1; fork begin #1; check("pulse-asserted"); end join_none
            #3 rst_n = 1;          // P+7
            #1; fork begin #1; check("pulse-released"); end join_none   // P+8 : still 0 (no edge yet)
            @(posedge clk);
            #2 check("A");
            #1;
        end
    endtask

    // Reset asserted at P+3, held for 'n' edges, released at P+3 of a later cycle.
    task reset_hold;
        input integer n;
        integer i;
        begin
            rst_n = 0;
            #1; fork begin #1; check("hold-asserted"); end join_none
            for (i = 0; i < n; i = i + 1) cycle;
            rst_n = 1;
            #1; fork begin #1; check("hold-released"); end join_none
        end
    endtask

    integer k, j;
    initial begin
        rst_n = 1;
        #1 rst_n = 0;                 // genuine falling edge at t=1
        #1; fork begin #1; check("init-reset"); end join_none       // t=2
        @(posedge clk);               // t=5
        #2 check("A");
        #1;                           // t=8 = P+3
        cycle; cycle;
        rst_n = 1;                    // release away from a clock edge
        #1; fork begin #1; check("released"); end join_none
        cycles(40);                   // five full periods of the 8-state sequence

        // asynchronous pulse at each of the 8 states (+ extra offsets)
        for (k = 0; k < 20; k = k + 1) begin
            cycles(k % 11 + 1);
            async_pulse;
            cycles(3);
        end

        // reset held across edges at various states, released away from an edge
        for (k = 0; k < 12; k = k + 1) begin
            cycles(k + 1);
            reset_hold(1 + (k % 4));
            cycles(9);
        end

        // reset released just before an edge (P+9) -> that edge must count from 0000
        for (k = 0; k < 4; k = k + 1) begin
            cycles(2 + k);
            rst_n = 0;
            #1; fork begin #1; check("pre-asserted"); end join_none
            cycle;
            #6 rst_n = 1;             // P+9 of the cycle after (1 unit before the edge)
            @(posedge clk);
            #2 check("A-after-late-release");
            #1;
            cycles(10);
        end

        // reset asserted just after an edge and released just before the next edge
        for (k = 0; k < 3; k = k + 1) begin
            cycles(3 + k);
            rst_n = 0;                // P+3
            #1; fork begin #1; check("short-asserted"); end join_none
            #4;                       // P+8
            check("short-held");
            rst_n = 1;                // P+8 release, edge at P+10 counts from 0000
            #1; fork begin #1; check("short-released"); end join_none
            @(posedge clk);
            #2 check("A");
            #1;
            cycles(9);
        end

        // long free run
        cycles(300);
        // random reset activity
        for (j = 0; j < 40; j = j + 1) begin
            cycles($urandom % 9 + 1);
            if ($urandom % 2) async_pulse; else reset_hold($urandom % 3 + 1);
        end
        cycles(30);
        #1 $finish;
    end

    final begin
        $display("Hint: Total mismatched samples is %1d out of %1d samples", errors, samples);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
