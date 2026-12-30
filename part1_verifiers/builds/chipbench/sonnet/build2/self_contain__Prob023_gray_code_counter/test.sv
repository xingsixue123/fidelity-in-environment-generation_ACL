// Testbench for the Gray code counter (increments every 2nd clock edge, async active-low reset).
// Cycle layout (P = clk posedge, period 10): reset changes at P+3 (or glitch P+3..P+5), compares at
// P+5, P+8 and P'+2.
module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n;
    wire [3:0] g_ref, g_dut;

    integer errors  = 0;
    integer samples = 0;
    integer i, j, n, a;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .gray_out(g_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .gray_out(g_dut));

    task automatic check(input integer tag);
        begin
            samples = samples + 1;
            if (g_ref !== g_dut) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0d tag=%0d rst_n=%b gray ref=%b dut=%b", $time, tag, rst_n, g_ref, g_dut);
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

    // reset pulse completely between two clock edges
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
        #1 rst_n = 0;                       // genuine falling edge
        #1;                                 // t=2 (outputs are only compared from the first clock edge on)
        @(posedge clk); #2 check(3);
        #1;                                 // P+3
        step(0); step(0);
        // long free run: 5 complete wraps (32 edges each)
        run(170);
        // reset after each possible count of edges since release (both phase parities), then run a few edges
        for (n = 1; n <= 40; n = n + 1) begin
            step(0);
            run(n);
        end
        // async glitches after n edges (both parities), then run
        for (n = 0; n <= 36; n = n + 1) begin
            step(0); run(n);
            glitch;
            run(5 + (n % 3));
        end
        // multi-edge resets of varying length, random run lengths
        for (i = 0; i < 300; i = i + 1) begin
            a = 1 + ($urandom % 3);
            for (j = 0; j < a; j = j + 1) step(0);
            run($urandom % 40);
            if (($urandom % 3) == 0) glitch;
            run($urandom % 9);
        end
        run(100);
        #1 $finish;
    end

    final begin
        $display("Simulation finished at %0d", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #100000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule
