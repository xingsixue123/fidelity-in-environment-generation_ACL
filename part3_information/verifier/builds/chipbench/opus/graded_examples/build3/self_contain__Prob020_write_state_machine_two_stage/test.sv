`timescale 1 ps/1 ps
`default_nettype wire

// Stimulus: data is driven with nonblocking assignments right at the rising edge (the DUT
// samples it at the following rising edge). rst (asynchronous, active low) is only changed in
// the middle of a clock phase, never on an edge and never on a sampling instant.
// A reset is "armed" between two bits and executed together with the next bit, so every bit
// sent before it is sampled before the reset and the next bit is the first one after release.
module tb_stim (
    input            clk,
    output logic     rst,
    output logic     data
);
    int pend = 0, pa = 0, pd = 0, pn = 0;   // armed reset: 1 short pulse, 2 long reset, 3 release

    task automatic bit1(input logic b);
        if (pend == 2) begin
            @(posedge clk); data <= $urandom % 2;
            #pa rst = 1'b0;                                     // asserted mid-phase
            repeat (pn - 1) begin @(posedge clk); data <= $urandom % 2; end
            @(posedge clk); data <= b;                          // held over pn rising edges
            #pd rst = 1'b1;                                     // released mid-phase
        end else begin
            @(posedge clk); data <= b;
            if (pend == 1) begin #pa rst = 1'b0; #pd rst = 1'b1; end    // between two edges
            else if (pend == 3) begin #pd rst = 1'b1; end
        end
        pend = 0;
    endtask

    task automatic arm_short(input int a_, input int d_);            // a_ + d_ <= 8, never 4
        pend = 1; pa = a_; pd = d_;
    endtask
    task automatic arm_long(input int a_, input int n_, input int r_);
        pend = 2; pa = a_; pn = n_; pd = r_;
    endtask

    task automatic bits(input logic [31:0] v, input int n);   // v[n-1] first
        for (int i = n - 1; i >= 0; i--) bit1(v[i]);
    endtask

    task automatic rnd(input int n);
        repeat (n) bit1($urandom % 2);
    endtask

    // drive the FSM from S0 into state s (s ones, separated by random zeros)
    task automatic to_state(input int s);
        repeat (s) begin
            if ($urandom % 2) bits(0, 1 + $urandom % 2);
            bit1(1'b1);
        end
    endtask

    int i, j, k;
    initial begin
        rst  = 1'b1;            // before the first reset the output is don't care
        data = 1'b0;
        #2 rst = 1'b0;          // asynchronous assertion between edges
        @(posedge clk); data <= $urandom % 2;
        pend = 3; pd = 3;       // released mid-phase after the next edge

        // ---------------- directed ----------------
        bits(4'b0000, 4);                                  // S0 holds on 0
        bits(4'b1111, 4); bits(1'b1, 1);                   // S1..S4, S4 -1-> S1
        bits(3'b111, 3); bits(1'b0, 1);                    // S4 again, S4 -0-> S0
        bits(7'b1010101, 7); bits(2'b00, 2);               // zeros hold S1/S2/S3
        bits(12'b1001_0001_0000, 12); bits(4'b0001, 4);    // long holds, then S4 -0-> S0
        bits(8'b1111_1111, 8); bits(8'b1111_0111, 8);      // S4 -> S1 -> ... -> S4 back to back
        bits(5'b11110, 5); bits(5'b11110, 5);
        // reset in every state (S4: flag must drop at once), for every kind of reset
        for (k = 0; k < 4; k++) begin
            for (i = 0; i <= 4; i++) begin
                arm_long(2, 1, 3); bits(2'b00, 2);             // known start: S0
                to_state(i);
                case (k)
                    0: arm_short(1 + (i % 2), 1);              // short pulse between edges
                    1: arm_short(2, 6);                        // pulse spanning the falling edge
                    2: arm_long(1 + (i % 3), 1 + (i % 2), (i % 2) ? 2 : 7);   // held over edges
                    default: arm_short(6, 2);                  // late pulse
                endcase
                bits(4'b1111, 4); bits(2'b00, 2);              // counting restarts from S0
            end
        end
        // reset exactly in the cycle where S4 is entered / left
        bits(4'b0000, 4); bits(4'b1111, 4); arm_short(1, 2); bits(4'b1111, 4); bits(1'b0, 1);
        bits(3'b111, 3); arm_short(2, 6); bits(1'b1, 1); bits(4'b1111, 4); bits(1'b0, 1);

        // ---------------- random ----------------
        for (i = 0; i < 3000; i++) begin
            k = $urandom % 100;
            bit1((k < 55) ? 1'b1 : 1'b0);
            j = $urandom % 300;
            if (j < 3)      arm_short(1 + $urandom % 2, 1);
            else if (j < 5) arm_short(6 + $urandom % 2, 1);
            else if (j < 7) arm_long(1 + $urandom % 3, 1 + $urandom % 3, 1 + $urandom % 3);
        end
        for (i = 0; i < 1000; i++) bit1($urandom % 2);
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

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref)) begin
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
