`timescale 1 ps/1 ps
`default_nettype wire

// Stimulus: data is driven with nonblocking assignments right at the rising edge (the DUT
// samples it at the following rising edge). rst (active low) is only changed in the middle of
// a clock phase. The prompt does not say whether the reset is synchronous or asynchronous, so
// every reset is held over at least one rising edge, and flag is not compared between the
// assertion of rst and the next rising edge (async designs clear it at once, sync ones at the edge).
// A reset is "armed" between two bits and executed together with the next bit, so every bit
// sent before it is sampled before the reset and the next bit is the first one after release.
module tb_stim (
    input            clk,
    output logic     rst,
    output logic     data
);
    localparam logic [3:0] PAT = 4'b1011;   // time order: MSB first

    int pend = 0, pa = 0, pd = 0, pn = 0;   // armed reset: 2 = reset over pn edges, 3 = release

    task automatic bit1(input logic b);
        if (pend == 2) begin
            @(posedge clk); data <= $urandom % 2;
            #pa rst = 1'b0;                                     // asserted mid-phase
            repeat (pn - 1) begin @(posedge clk); data <= $urandom % 2; end
            @(posedge clk); data <= b;                          // held over pn rising edges
            #pd rst = 1'b1;                                     // released mid-phase
        end else begin
            @(posedge clk); data <= b;
            if (pend == 3) begin #pd rst = 1'b1; end
        end
        pend = 0;
    endtask

    task automatic arm_long(input int a_, input int n_, input int r_);   // n_ >= 1
        pend = 2; pa = a_; pn = n_; pd = r_;
    endtask

    task automatic bits(input logic [31:0] v, input int n);   // v[n-1] first
        for (int i = n - 1; i >= 0; i--) bit1(v[i]);
    endtask

    task automatic rnd(input int n);
        repeat (n) bit1($urandom % 2);
    endtask

    // one chunk of biased-random traffic (frequent / overlapping matches, near misses)
    task automatic chunk();
        int k;
        k = $urandom % 100;
        if (k < 30)      bits(PAT, 4);
        else if (k < 38) bits(8'b1011_0111, 8);                        // overlapping (2 matches)
        else if (k < 46) bits(7'b1011_011, 7);                         // overlap at distance 3
        else if (k < 52) bits(6'b10_1011, 6);                          // 1010 -> 10 fallback
        else if (k < 70) bits(PAT ^ (4'd1 << ($urandom % 4)), 4);      // near miss
        else if (k < 80) bits(PAT >> (1 + $urandom % 3), 3);           // prefix
        else             rnd(1 + $urandom % 5);
    endtask

    int i, j;
    initial begin
        rst  = 1'b1;            // before the first reset the output is don't care
        data = 1'b0;
        #2 rst = 1'b0;
        @(posedge clk); data <= $urandom % 2;
        pend = 3; pd = 3;       // released mid-phase after the next edge

        // ---------------- directed ----------------
        bits(PAT, 4); bits(4'b0000, 4);                                   // right after reset
        bits(8'b1011_0111, 8); bits(4'b0000, 4);                          // "10110111": two detections
        bits(10'b1011011011, 10); bits(4'b0000, 4);                       // chain at distance 3
        bits(12'b1011_1011_1011, 12); bits(4'b0000, 4);                   // back to back (distance 4)
        bits(6'b101011, 6); bits(7'b1101011, 7); bits(4'b0000, 4);        // "1010" -> "10"
        bits(7'b1111011, 7); bits(7'b100_1011, 7); bits(4'b0000, 4);      // "11" stays "1", "100" -> S0
        bits(8'b0101_1011, 8); bits(9'b10111_1011, 9); bits(4'b0000, 4);
        for (i = 0; i < 4; i++) begin                                     // near misses in every bit
            bits(4'b0000, 4); bits(PAT ^ (4'd1 << i), 4);
            bits(4'b1111, 4); bits(PAT ^ (4'd1 << i), 4);
        end
        bits(4'b0000, 4); bits(3'b101, 3); bits(3'b001, 3); bits(4'b1001, 4); bits(4'b1010, 4);
        bits(4'b0000, 4);
        // reset after i bits of the pattern (also i = 4: accept state entered, flag not yet high,
        // and i = 5: flag high)
        for (i = 1; i <= 5; i++) begin
            bits(4'b0000, 4);
            bits({PAT, 1'b0} >> (5 - i), i);
            arm_long(1 + (i % 3), 1 + (i % 2), (i % 2) ? 2 : 7);
            bits(PAT, 4 - ((i > 4) ? 4 : i));                             // remaining bits (must not match)
            bits(4'b0000, 4);
            bits(PAT >> (4 - ((i > 4) ? 4 : i)), (i > 4) ? 4 : i);
            arm_long(7, 2, 3);
            bits(PAT, 4);                                                 // full pattern after reset
            rnd(3);
        end
        bits(PAT, 4); arm_long(2, 1, 6); bits(3'b011, 3); bits(4'b0000, 4);   // "1" + "011" split by reset
        bits(3'b101, 3); arm_long(6, 3, 2); bits(1'b1, 1); bits(4'b0000, 4);
        bits(4'b0000, 4);

        // ---------------- biased random ----------------
        for (i = 0; i < 900; i++) begin
            chunk();
            if (($urandom % 100) < 4) arm_long(1 + $urandom % 3, 1 + $urandom % 3, 1 + $urandom % 3);
        end
        // ---------------- pure random ----------------
        for (i = 0; i < 1500; i++) begin
            bit1($urandom % 2);
            if (($urandom % 250) == 0) arm_long(6 + $urandom % 3, 1 + $urandom % 2, 1 + $urandom % 3);
        end
        repeat (10) bit1($urandom % 2);
        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_flag = 0, errortime_flag = 0, samples = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // rising edges at 5, 15, 25, ...

    logic rst, data;
    logic flag_ref, flag_dut;

    tb_stim stim1 (.clk(clk), .rst(rst), .data(data));

    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    // Between the assertion of rst and the next rising edge (or its release) flag is don't care:
    // the prompt does not fix whether the active-low reset is synchronous or asynchronous.
    logic dc_flag = 1'b0;
    always @(negedge rst) dc_flag = 1'b1;
    always @(posedge clk or posedge rst) dc_flag = 1'b0;

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (!dc_flag && (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref))) begin
                if (errors_flag == 0) errortime_flag = $time;
                errors_flag++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_flag) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", errors_flag, errortime_flag);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
