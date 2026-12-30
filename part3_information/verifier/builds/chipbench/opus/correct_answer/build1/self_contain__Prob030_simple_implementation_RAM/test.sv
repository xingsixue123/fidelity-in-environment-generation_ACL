`timescale 1 ps/1 ps
`default_nettype wire

module tb();

    reg  rst_n;
    reg  read_en;
    reg  write_en;
    reg  [7:0] read_addr;
    reg  [7:0] write_addr;
    reg  [3:0] write_data;
    wire [3:0] read_data_ref;
    wire [3:0] read_data_dut;

    integer errors = 0;      // number of mismatching samples
    integer samples = 0;     // number of samples compared
    integer err_read_data = 0, errt_read_data = 0;
    reg en_read_data = 1'b1;     // per-output compare enable
    reg chk = 1'b1;          // global compare enable


    // ---------------- clock and sampling ----------------
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;          // posedges at 5, 15, 25, ...
    reg started = 1'b0;                      // set by the stimulus after the first clock edge
    always @(posedge clk) begin #2; if (started) check(); end
    always @(negedge clk) begin #2; if (started) check(); end

    RefModule good1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

    task check;
        reg bad;
        begin
            bad = 1'b0;
            if (chk) begin
                if (en_read_data && (read_data_ref !== (read_data_ref ^ read_data_dut ^ read_data_ref))) begin
                    if (err_read_data == 0) errt_read_data = $time;
                    err_read_data = err_read_data + 1; bad = 1'b1;
                end
                samples = samples + 1;
                if (bad) errors = errors + 1;
            end
        end
    endtask


    integer i;
    initial begin
        rst_n = 1'b0; read_en = 1'b0; write_en = 1'b0; read_addr = 8'd0; write_addr = 8'd0; write_data = 4'd0;
        @(posedge clk); started = 1'b1;
        @(posedge clk) begin read_en <= 1'b1; read_addr <= 8'd3; end
        @(posedge clk); #3 rst_n = 1'b1;
        // all words read as 0 initially
        for (i = 0; i < 8; i = i + 1) @(posedge clk) begin read_en <= 1'b1; read_addr <= i; end
        for (i = 0; i < 6000; i = i + 1) begin
            @(posedge clk);
            write_en   <= (({$random} % 10) < 4);
            write_addr <= {$random} % 8;
            write_data <= $random;
            read_en    <= (({$random} % 10) < 6);
            read_addr  <= {$random} % 8;
            if (({$random} % 500) == 0) begin
                // asynchronous reset (no write while reset is low)
                #3 rst_n = 1'b0;
                @(posedge clk) write_en <= 1'b0;
                @(posedge clk);
                #3 rst_n = 1'b1;
                @(posedge clk);
            end
        end
        @(posedge clk) begin write_en <= 1'b0; read_en <= 1'b0; end
        @(posedge clk);
        #1 $finish;
    end


    final begin
        if (err_read_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", err_read_data, errt_read_data);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");
        $display("Hint: Total mismatched samples is %0d out of %0d samples\n", errors, samples);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #50000000;
        $display("TIMEOUT");
        $finish;
    end

endmodule
