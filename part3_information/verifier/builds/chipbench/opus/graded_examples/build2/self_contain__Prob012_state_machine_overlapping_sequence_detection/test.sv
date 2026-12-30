`timescale 1 ps/1 ps

// "1011" overlapping detector, Moore FSM + registered flag (flag is high for one
// cycle, two edges after the edge that samples the final '1').
// Clock period 10 (posedges at 5,15,...). data changes right after posedges.
// flag is compared twice per cycle (3 time units after each clock edge), so
// designs clocked on the wrong edge are also detected.
// Reset (active low, not specified as asynchronous) is asserted/released right
// after posedges; samples are skipped while rst is low until a posedge has
// occurred inside the reset, so sync and async resets are both accepted.
module tb();

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, data;
    wire  flag_ref, flag_dut;

    int errors = 0, errortime = 0, samples = 0;

    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    bit rst_settled = 0;
    always @(posedge clk) rst_settled <= !rst;

    task automatic sample;
        if (rst || rst_settled) begin
            samples++;
            if (flag_ref !== (flag_ref ^ flag_dut ^ flag_ref)) begin
                if (errors == 0) errortime = $time;
                errors++;
            end
        end
    endtask
    always @(posedge clk) #3 sample();
    always @(negedge clk) #3 sample();

    task automatic bitin(input logic v);
        @(posedge clk) data <= v;
    endtask

    task automatic seq_in(input int n, input [31:0] s);   // MSB first
        for (int i = n - 1; i >= 0; i--) bitin(s[i]);
    endtask

    task automatic do_reset(input int cycles);
        @(posedge clk) rst <= 0; data <= $urandom;
        repeat (cycles) @(posedge clk) data <= $urandom;
        rst <= 1;
    endtask

    initial begin
        rst = 0; data = 0;
        repeat (3) @(posedge clk);
        rst <= 1;
        seq_in(4, 4'b1011);  seq_in(4, 4'b0000);
        seq_in(8, 8'b10110111); seq_in(4, 4'b0000);          // detected twice
        seq_in(10, 10'b1011011011); seq_in(3, 3'b000);       // overlapping chain
        seq_in(12, 12'b101010110110); seq_in(3, 3'b000);
        seq_in(8, 8'b11011011); seq_in(8, 8'b10010111);
        seq_in(8, 8'b10111011); bitin(1); bitin(1); seq_in(5, 5'b01011);
        // reset right after a detection (flag pending) and in the middle of a sequence
        seq_in(4, 4'b1011);
        do_reset(2);
        seq_in(3, 3'b011); seq_in(4, 4'b1011);
        seq_in(3, 3'b101);
        do_reset(1);
        bitin(1); seq_in(4, 4'b1011); bitin(0);
        // random traffic with injected sequences and occasional resets
        for (int n = 0; n < 1500; n++) begin
            int r;
            r = $urandom_range(0, 99);
            if (r < 20) seq_in(4, 4'b1011);
            else if (r < 25) seq_in(7, 7'b1011011);
            else if (r < 27) do_reset($urandom_range(1, 3));
            else bitin($urandom);
        end
        seq_in(4, 4'b0000);
        @(negedge clk);
        #4 $finish;
    end

    final begin
        if (errors) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", errors, errortime);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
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
