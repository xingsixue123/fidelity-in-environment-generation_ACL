`timescale 1 ps/1 ps

// 4-bit Johnson counter.  Clock period 10; Q compared at every negedge and 1 unit before every posedge.
// Free running for many periods; asynchronous resets asserted between a posedge
// and the next negedge in every counter state (Q must be 0000 at once), resets
// held over several edges, and short rst_n pulses containing no clock edge.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    wire [3:0] Q_ref, Q_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .Q(Q_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .Q(Q_dut));

    // outputs are sampled at every negedge and 1 time unit before every posedge
    event tb_sample_ev;
    always @(negedge clk) begin -> tb_sample_ev; #4 -> tb_sample_ev; end
    always @(tb_sample_ev) begin
        samples++;
        if (Q_ref !== (Q_ref ^ Q_dut ^ Q_ref)) begin
            if (errors == 0) errortime = $time;
            errors++;
        end
    end

    task automatic async_reset(input int cycles);
        @(posedge clk); #2 rst_n = 1'b0;
        repeat (cycles) @(posedge clk);
        @(negedge clk); #2 rst_n = 1'b1;
    endtask

    task automatic short_pulse();
        @(posedge clk); #2 rst_n = 1'b0; #2 rst_n = 1'b1;
    endtask

    initial begin
        rst_n = 1'b0;
        #23 rst_n = 1'b1;
        repeat (40) @(posedge clk);
        for (int s = 0; s < 8; s++) begin
            repeat (s) @(posedge clk);
            async_reset(0);
            repeat (3) @(posedge clk);
        end
        for (int s = 0; s < 8; s++) begin
            repeat (s) @(posedge clk);
            short_pulse();
            repeat (2) @(posedge clk);
        end
        async_reset(4);
        repeat (30) @(posedge clk);
        repeat (40) begin
            repeat ($urandom_range(0, 20)) @(posedge clk);
            if ($urandom_range(0, 1)) short_pulse(); else async_reset($urandom_range(0, 3));
        end
        repeat (20) @(posedge clk);
        @(negedge clk);
        #1 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "Q", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "Q");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000
        $display("TIMEOUT");
        $finish();
    end

endmodule
