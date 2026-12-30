`timescale 1 ps/1 ps
`default_nettype wire

// Stimulus: only rst_n (asynchronous, active low). It is changed in the middle of clock phases
// (never on an edge or a sampling instant) so that samples fall between an assertion/release
// and the next rising edge. Resets are applied after every number of cycles 0..13 so the
// sequence is interrupted at every phase, both as short pulses between two edges and as
// resets held over several edges.
module tb_stim (
    input            clk,
    output logic     rst_n
);
    task automatic pulse_short(input int t_assert, input int dur);   // call right after a posedge
        #t_assert rst_n = 1'b0;
        #dur      rst_n = 1'b1;
    endtask

    task automatic reset_long(input int t_assert, input int ncyc, input int t_release);
        #t_assert rst_n = 1'b0;
        repeat (ncyc) @(posedge clk);
        #t_release rst_n = 1'b1;
    endtask

    int i, k;
    initial begin
        rst_n = 1'b1;           // before the first reset the output is don't care
        #2  rst_n = 1'b0;       // asynchronous assertion between edges
        #11 rst_n = 1'b1;       // release at t=13 (mid-phase)
        repeat (40) @(posedge clk);                    // several full periods
        // short pulses after every number of cycles (all phases of the sequence)
        for (i = 0; i < 14; i++) begin
            repeat (i) @(posedge clk);
            pulse_short(1 + (i % 2), 1);
            repeat (8) @(posedge clk);
        end
        // pulses spanning the falling edge
        for (i = 0; i < 14; i++) begin
            repeat (i) @(posedge clk);
            pulse_short(2, 6);
            repeat (3) @(posedge clk);
        end
        // reset held over several rising edges, released at various points of a phase
        for (i = 0; i < 14; i++) begin
            repeat (i) @(posedge clk);
            reset_long(1 + (i % 3), 1 + (i % 4), (i % 2) ? 3 : 7);
            repeat (14) @(posedge clk);
        end
        // late pulse (between the falling and the next rising edge)
        for (i = 0; i < 7; i++) begin
            repeat (i + 6) @(posedge clk);
            pulse_short(6, 2);
        end
        repeat (30) @(posedge clk);
        // long free-running stretch
        repeat (300) @(posedge clk);
        // random resets
        for (i = 0; i < 150; i++) begin
            repeat ($urandom_range(0, 15)) @(posedge clk);
            k = $urandom % 3;
            if (k == 0)      pulse_short(1 + $urandom % 2, 1);
            else if (k == 1) pulse_short(6 + $urandom % 2, 1);
            else             reset_long(1 + $urandom % 3, 1 + $urandom % 3, 6 + $urandom % 3);
        end
        repeat (20) @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    int errors = 0, errortime = 0, errors_data = 0, errortime_data = 0, samples = 0;

    reg clk = 0;
    initial forever #5 clk = ~clk;   // rising edges at 5, 15, 25, ...

    logic rst_n;
    logic data_ref, data_dut;

    tb_stim stim1 (.clk(clk), .rst_n(rst_n));

    RefModule good1 (.clk(clk), .rst_n(rst_n), .data(data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .data(data_dut));

    // race-free sampling: 1 time unit before every clock edge (t = 4, 9, 14, ...)
    initial begin
        #4;
        forever begin
            samples++;
            if (data_ref !== (data_ref ^ data_dut ^ data_ref)) begin
                if (errors_data == 0) errortime_data = $time;
                errors_data++;
                if (errors == 0) errortime = $time;
                errors++;
            end
            #5;
        end
    end

    final begin
        if (errors_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "data", errors_data, errortime_data);
        else $display("Hint: Output '%s' has no mismatches.", "data");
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
