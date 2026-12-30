`timescale 1 ps/1 ps

module tb();
    reg clk = 1'b0;
    initial forever #5 clk = ~clk;

    logic rst_n;
    logic read_en;
    logic write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    wire  [3:0] read_data_ref;
    wire  [3:0] read_data_dut;

    reg chk_en = 1'b1;   // sampling enable (stimulus may clear it, e.g. while an unspecified-type reset is active)
    integer errors = 0, samples = 0;
    integer err_read_data = 0, errt_read_data = 0;

    RefModule  good1 (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_ref) );

    TopModule  top_module1 (
        .clk(clk),
        .rst_n(rst_n),
        .read_en(read_en),
        .write_en(write_en),
        .read_addr(read_addr),
        .write_addr(write_addr),
        .write_data(write_data),
        .read_data(read_data_dut) );

    task automatic tb_sample;
        bit bad;
        bad = 1'b0;
        if (chk_en) begin
            samples = samples + 1;
            if (read_data_ref !== (read_data_ref ^ read_data_dut ^ read_data_ref)) begin   // reference X bits = don't care
                if (err_read_data == 0) errt_read_data = $time;
                err_read_data = err_read_data + 1;
                bad = 1'b1;
            end
            if (bad) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin #2 tb_sample; end
    always @(negedge clk) begin #2 tb_sample; end

    task automatic tb_reset_pulse(input integer ncyc);
        @(posedge clk); #3 rst_n = 1'b0;
        repeat (ncyc) @(negedge clk);
        rst_n = 1'b1;
    endtask

    initial begin : stimulus

        integer k;
        rst_n = 1'b0; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        repeat (3) @(negedge clk);
        rst_n = 1'b1;
        // read every location before any write: all 0
        for (k = 0; k < 8; k = k + 1) begin @(negedge clk); read_en = 1; read_addr = k; end
        // write every location, read back
        for (k = 0; k < 8; k = k + 1) begin @(negedge clk); read_en = 0; write_en = 1; write_addr = k; write_data = 15 - k; end
        for (k = 0; k < 8; k = k + 1) begin @(negedge clk); write_en = 0; read_en = 1; read_addr = 7 - k; end
        // read_en low holds read_data
        @(negedge clk); read_en = 0; read_addr = 3; repeat (3) @(negedge clk);
        // simultaneous read and write of different addresses
        for (k = 0; k < 8; k = k + 1) begin @(negedge clk); read_en = 1; write_en = 1; write_addr = k; write_data = k; read_addr = (k + 1) % 8; end
        for (k = 0; k < 3000; k = k + 1) begin
            @(negedge clk);
            read_en = $urandom; write_en = $urandom;
            read_addr = $urandom % 8; write_addr = $urandom % 8; write_data = $urandom;
            if (k % 600 == 599) begin
                tb_reset_pulse(1 + $urandom % 2);
            end
        end
        @(negedge clk); read_en = 0; write_en = 0; repeat (3) @(negedge clk);
        #1 $finish;
    end

    final begin
        if (err_read_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", err_read_data, errt_read_data);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");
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
