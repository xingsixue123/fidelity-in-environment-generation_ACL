// Testbench for the pulse synchroniser (clk_fast period 100, clk_slow period 1000, async active-low reset).
// clk_slow rising edges are at 80+1000k, i.e. 30 after a clk_fast rising edge (50+100k): the two clocks never coincide.
// data_in is a single clk_fast-cycle pulse with large gaps (>= 5 slow cycles), applied away from the clk_fast edges.
module tb;
    reg clk_fast = 0;
    always #50 clk_fast = ~clk_fast;
    wire clk = clk_fast;

    reg clk_slow = 0;
    initial begin
        #80 clk_slow = 1;
        forever #500 clk_slow = ~clk_slow;
    end

    reg  rst_n;
    reg  data_in;
    wire y_ref, y_dut;

    RefModule ref_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(y_ref));
    TopModule dut_i (.clk_fast(clk_fast), .clk_slow(clk_slow), .rst_n(rst_n), .data_in(data_in), .data_out(y_dut));

    localparam W = 1;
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
            if (differs(y_ref, y_dut, {W{1'b1}})) begin
                errors = errors + 1;
                if (errors <= 10)
                    $display("MISMATCH t=%0t rst_n=%b data_in=%b data_out ref=%b dut=%b", $time, rst_n, data_in, y_ref, y_dut);
            end
        end
    endtask

    // fast clock: posedge-10, posedge+20, negedge+20 ; slow clock: posedge-10, posedge+20, negedge-10, negedge+20
    initial begin
        #40 check;
        forever begin
            #30 check;
            #50 check;
            #20 check;
        end
    end
    always @(posedge clk_slow) begin
        #20 check;
        #470 check;                       // slow negedge - 10
    end
    always @(negedge clk_slow) begin
        #20 check;
        #470 check;                       // slow posedge - 10
    end

    // inputs change at posedge+10; asynchronous reset events at posedge+40 (call right after cyc)
    task automatic cyc;     begin @(posedge clk); #10; end endtask
    task automatic rst_on;  begin #30 rst_n = 0; end endtask
    task automatic rst_off; begin #30 rst_n = 1; end endtask

    // single clk_fast-cycle pulse on data_in (sampled at exactly one clk_fast edge)
    task automatic pulse;
        begin data_in = 1; cyc; data_in = 0; end
    endtask

    integer k, n, run, gap;
    initial begin
        rst_n = 1; data_in = 0;
        #5 rst_n = 0;
        data_in = 1;                           // sampled high during reset: no effect
        repeat (3) cyc;
        data_in = 0;
        #30 rst_n = 1;                         // release at posedge+40
        repeat (60) cyc;
        // isolated pulses at every phase of clk_fast relative to clk_slow (10 phases, several rounds)
        for (k = 0; k < 40; k = k + 1) begin
            pulse;
            repeat (65 + (k % 10) + (k / 10) * 3) cyc;
        end
        // pulses with random large gaps (5..20 slow cycles)
        for (k = 0; k < 40; k = k + 1) begin
            pulse;
            repeat (50 + ($urandom % 150)) cyc;
        end
        // asynchronous reset at different moments after a pulse: before the slow domain saw it, while the output
        // pulse is high, and afterwards. The reset is held for a few edges or is a short pulse.
        for (k = 0; k < 30; k = k + 1) begin
            pulse;
            repeat (k) cyc;                    // 0..29 fast cycles after the sampling edge
            rst_on;
            case (k % 3)
                0: begin #20 rst_n = 1; end                 // pulse that spans no clock edge of either clock... (+20)
                1: begin repeat (3) cyc; rst_off; end
                2: begin repeat (14) cyc; rst_off; end      // spans a slow clock edge
            endcase
            repeat (70) cyc;
        end
        // a reset pulse while the flag is toggled and a pulse arrives right after the release
        pulse; repeat (3) cyc; rst_on; repeat (2) cyc; rst_off; pulse; repeat (80) cyc;
        pulse; repeat (12) cyc; rst_on; repeat (2) cyc; rst_off; cyc; pulse; repeat (80) cyc;
        // more random pulses
        for (k = 0; k < 40; k = k + 1) begin
            pulse;
            repeat (45 + ($urandom % 120)) cyc;
        end
        repeat (60) cyc;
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
