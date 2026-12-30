`timescale 1 ps/1 ps

module tb();

    // ---------------- statistics ----------------
    int tb_errors = 0;      // samples with at least one mismatching output
    int tb_samples = 0;     // number of comparison points
    int tb_errortime = 0;
    int tb_refx = 0;        // checked output samples where the reference is (partly) X: don't care bits
    bit tb_chk = 0;         // global compare enable
    int tb_err_read_data = 0; int tb_errtime_read_data = 0; bit tb_en_read_data = 1;

    // ---------------- clocks ----------------
    logic clk = 1'b0;
    initial forever #5 clk = ~clk;

    // ---------------- DUT inputs / outputs ----------------
    logic rst_n;
    logic read_en;
    logic write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    wire  [3:0] read_data_ref;
    wire  [3:0] read_data_dut;


    // Only addresses 0..7 are used (depth 8). A read and a write of the same address in the same
    // cycle (read-during-write) is never applied. Whether a reset clears the memory contents is
    // not specified: after a reset in the middle of the test all 8 words are rewritten before any
    // read (the first reset only relies on the "initialized to 0000" requirement).
    task automatic tb_cycle(input int pr, input int pw);
        logic [2:0] ra, wa;
        ra = $urandom; wa = $urandom;
        @(posedge clk) begin
            read_en <= ($urandom_range(0,99) < pr); write_en <= ($urandom_range(0,99) < pw);
            read_addr <= {5'd0, ra}; write_addr <= {5'd0, wa}; write_data <= $urandom;
            if (ra == wa) write_en <= 1'b0;
        end
    endtask
    task automatic tb_fill();
        for (int a = 0; a < 8; a++) @(posedge clk) begin
            read_en <= 0; write_en <= 1; write_addr <= a; write_data <= $urandom;
        end
    endtask


    RefModule good1 (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_ref) );

    TopModule top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_dut) );

    // ---------------- comparison ----------------
    task automatic tb_check();
        bit tb_any;
        tb_any = 1'b0;
        if (tb_en_read_data && $isunknown(read_data_ref)) tb_refx++;
        if (tb_en_read_data && (read_data_ref !== (read_data_ref ^ read_data_dut ^ read_data_ref))) begin
            if (tb_err_read_data == 0) tb_errtime_read_data = $time;
            tb_err_read_data++;
            tb_any = 1'b1;
        end
        tb_samples++;
        if (tb_any) begin
            if (tb_errors == 0) tb_errortime = $time;
            tb_errors++;
        end
    endtask

    always @(negedge clk) if (tb_chk) tb_check();

    // ---------------- stimulus ----------------
    initial begin : tb_stimulus
        rst_n = 1; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        #1 rst_n = 0;
        tb_chk = 1;
        repeat (3) @(posedge clk);
        #2 rst_n = 1;
        // every word reads 0 initially
        for (int a = 0; a < 8; a++) @(posedge clk) begin read_en <= 1; read_addr <= a; end
        // write all, read all
        for (int a = 0; a < 8; a++) @(posedge clk) begin read_en <= 0; write_en <= 1; write_addr <= a; write_data <= 15 - a; end
        for (int a = 0; a < 8; a++) @(posedge clk) begin write_en <= 0; read_en <= 1; read_addr <= 7 - a; end
        // read_en low: read_data holds
        @(posedge clk) begin read_en <= 0; read_addr <= 3; end
        repeat (3) @(posedge clk);
        // simultaneous read and write of different addresses
        repeat (300) tb_cycle(60, 60);
        // asynchronous reset: read_data cleared at once
        @(posedge clk) begin read_en <= 0; write_en <= 0; end
        #2 rst_n = 0;
        @(posedge clk);
        #3 rst_n = 1;
        tb_fill();
        repeat (1500) tb_cycle(50, 50);
        repeat (10) begin
            @(posedge clk) begin read_en <= 0; write_en <= 0; end
            #($urandom_range(1,8)) rst_n = 0;
            repeat ($urandom_range(0,2)) @(posedge clk);
            #($urandom_range(1,8)) rst_n = 1;
            repeat ($urandom_range(0,3)) @(posedge clk);
            tb_fill();
            repeat ($urandom_range(20,100)) tb_cycle($urandom_range(20,90), $urandom_range(20,90));
        end
        @(posedge clk) begin read_en <= 0; write_en <= 0; end
        repeat (3) @(posedge clk);
        $finish;
    end

    final begin
        if (tb_err_read_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", tb_err_read_data, tb_errtime_read_data);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");
        $display("Hint: Total mismatched samples is %1d out of %1d samples (first at time %0d)\n", tb_errors, tb_samples, tb_errortime);
        if (tb_refx) $display("Hint: %0d checked output samples had reference bits that the specification leaves open (X = don't care).", tb_refx);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", tb_errors, tb_samples);
    end

    // watchdog
    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish();
    end

endmodule
