`timescale 1 ps/1 ps

// Clock: posedge at 5,15,25,...  negedge at 10,20,...
// data changes only right after a negedge (rst also at explicit off-edge times: asynchronous reset).
// flag is compared 1 ps before every clock edge (both edges).
module tb();
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic rst, data;
    wire  flag_ref, flag_dut;

    RefModule good1 (.clk(clk), .rst(rst), .data(data), .flag(flag_ref));
    TopModule top_module1 (.clk(clk), .rst(rst), .data(data), .flag(flag_dut));

    int errors = 0, samples = 0, errortime = 0;
    int err_f = 0, errt_f = 0;
    int n_flag = 0;
    integer seed = 2020;

    task automatic check();
        samples++;
        if (flag_ref === 1'b1) n_flag++;
        if (flag_ref !== flag_dut) begin
            if (errors == 0) errortime = $time;
            errors++;
            if (err_f == 0) errt_f = $time;
            err_f++;
        end
    endtask

    initial begin
        #4;
        forever begin check(); #5; end
    end

    task automatic send(input logic b);
        data = b;
        @(negedge clk);
    endtask

    task automatic send_bits(input logic [31:0] v, input int n);
        for (int i = n - 1; i >= 0; i--) send(v[i]);
    endtask

    // random bits with P(1) = pct %
    task automatic send_rand(input int n, input int pct);
        for (int i = 0; i < n; i++) send($urandom_range(0, 99) < pct);
    endtask

    // bring the FSM to S0 (via S4, observed through the reference's flag)
    task automatic goto_s0();
        send(1'b1);
        while (flag_ref !== 1'b1) send(1'b1);
        send(1'b0);
    endtask

    task automatic release_after(input int negedges);
        repeat (negedges) @(negedge clk);
        data = 1'b0;
        rst = 1'b1;
    endtask

    initial begin
        void'($urandom(seed));
        data = 1'b0;
        rst = 1'b1;
        #1 rst = 1'b0;                         // asynchronous reset from the start
        release_after(2);

        // directed: zeros held in every state, S4 exits on 0 and on 1
        send_bits(4'b1111, 4); send(1'b0); send(1'b0);
        send_bits(8'b1010_1010, 8); send_bits(4'b0000, 4);
        send_bits(12'b1001_0001_0000, 12); send_bits(4'b1000, 4);
        send_bits(4'b1111, 4); send_bits(4'b1111, 4); send(1'b0);   // S4 -1-> S1 ... S4 again
        send_bits(16'hFFFF, 16); send_bits(3'b000, 3);
        send_bits(4'b1111, 4); send(1'b1); send_bits(3'b111, 3); send(1'b0);
        for (int k = 0; k < 5; k++) begin       // k zeros between every 1
            for (int j = 0; j < 6; j++) begin send(1'b1); repeat (k) send(1'b0); end
        end

        // random with different densities of ones
        send_rand(300, 50);
        send_rand(200, 85);
        send_rand(200, 20);
        send_rand(200, 65);

        // asynchronous reset asserted between edges while flag is high
        goto_s0();
        send_bits(3'b111, 3);                  // S3
        data = 1'b1;
        @(posedge clk); #2 rst = 1'b0;         // the edge entered S4 (flag rose); flag must drop at once
        release_after(2);
        send_bits(3'b111, 3); send(1'b0);      // after reset 3 ones -> S3 only, no flag
        send(1'b1);                            // -> S4
        send_rand(10, 50);
        // reset while in S3 (released before any clock edge): afterwards a single 1 must NOT produce flag
        goto_s0();
        send_bits(3'b111, 3);
        data = 1'b0;
        @(posedge clk); #3 rst = 1'b0;
        release_after(1);
        send(1'b1); send_bits(4'b0000, 4); send_bits(3'b111, 3);
        send_rand(10, 50);

        // short reset pulses covering no clock edge, in every state
        for (int k = 0; k < 5; k++) begin
            goto_s0();
            repeat (k) send(1'b1);               // now in state S_k
            data = 1'b0;
            @(posedge clk); #1 rst = 1'b0; #2 rst = 1'b1;
            @(negedge clk);
            send_bits(4'b1111, 4); send_bits(2'b00, 2);
        end
        // pulse right after the edge that entered S4 (flag must drop at once and state go to S0)
        goto_s0();
        send_bits(3'b111, 3);
        data = 1'b1;
        @(posedge clk); #2 rst = 1'b0; #2 rst = 1'b1;
        @(negedge clk);
        send(1'b1); send_bits(3'b111, 3); send(1'b0);
        // pulse in the low half of the clock while in S4
        goto_s0();
        send_bits(4'b1111, 4);
        data = 1'b0;
        #2 rst = 1'b0; #2 rst = 1'b1;
        @(negedge clk);
        send_bits(4'b1111, 4); send(1'b0);

        // random resets in a random stream
        for (int k = 0; k < 25; k++) begin
            send_rand($urandom_range(3, 20), 60);
            data = $urandom_range(0, 1);
            @(posedge clk); #($urandom_range(1, 4)) rst = 1'b0;
            if ($urandom_range(0, 1)) begin #1 rst = 1'b1; @(negedge clk); end
            else release_after($urandom_range(1, 3));
        end
        send_rand(200, 55);
        #1 $finish;
    end

    final begin
        if (err_f) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "flag", err_f, errt_f);
        else $display("Hint: Output '%s' has no mismatches.", "flag");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
