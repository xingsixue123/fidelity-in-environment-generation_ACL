`timescale 1 ps/1 ps

// Dual-port RAM 8x4: reads of the initial (zero) contents, random writes and reads at addresses 0..7
// (simultaneous read/write of different addresses), read_en = 0 holding, asynchronous resets (read_data must be 0 at
// once). Not exercised (unspecified): addresses >= 8, reading and writing the same address in the same cycle.
// Whether reset clears the contents is not specified: after a reset in mid-run, read_data is not compared for reads
// of an address not written since that reset (until the next read of a written address).
module tb();
    logic rst_n;
    logic read_en;
    logic write_en;
    logic [7:0] read_addr;
    logic [7:0] write_addr;
    logic [3:0] write_data;
    wire [3:0] read_data_ref, read_data_dut;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    RefModule good1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_ref));
    TopModule top_module1 (.clk(clk), .rst_n(rst_n), .read_en(read_en), .write_en(write_en), .read_addr(read_addr), .write_addr(write_addr), .write_data(write_data), .read_data(read_data_dut));

    int errors = 0, samples = 0;
    int errc[1]; int errt[1];
    bit chk_en = 0;
    bit en_read_data = 1;

    task automatic note(input int i, inout bit bad);
        if (errc[i] == 0) errt[i] = $time;
        errc[i]++; bad = 1;
    endtask

    task automatic check();
        bit bad;
        bad = 0;
        if (chk_en) begin
            samples++;
            if (en_read_data && read_data_ref !== 'x && read_data_ref !== read_data_dut) note(0, bad);
            if (bad) errors++;
        end
    endtask

    // sample 1 ps before every clock edge
    initial begin #4; forever begin check(); #5; end end

    // assert rst_n 2 ps after a falling edge, release it 1..3 or 6..8 ps after a later falling edge
    task automatic async_reset(input int cycles);
        #2 rst_n = 0;
        repeat (cycles) @(negedge clk);
        #($urandom_range(0, 1) ? $urandom_range(1, 3) : $urandom_range(6, 8)) rst_n = 1;
    endtask
    bit [7:0] known = 8'hFF;     // address content is determined (initial zero or written since reset)
    bit rd_known = 1;
    always @(posedge clk) if (rst_n) begin
        if (read_en) rd_known <= known[read_addr[2:0]];
        if (write_en) known[write_addr[2:0]] <= 1'b1;
    end
    always @(negedge rst_n) rd_known <= 1;       // read_data is cleared by the reset
    always @* en_read_data = rd_known;
    task automatic mid_reset();
        async_reset($urandom_range(0, 2));
        known = 8'h00;
    endtask

    initial begin : stimulus
        rst_n = 0; read_en = 0; write_en = 0; read_addr = 0; write_addr = 0; write_data = 0;
        @(negedge clk); chk_en = 1;
        @(negedge clk); #3 rst_n = 1;
        for (int a = 0; a < 8; a++) begin read_en = 1; read_addr = a; @(negedge clk); end
        repeat (3000) begin
            read_en = ($urandom_range(0, 9) < 6); write_en = ($urandom_range(0, 9) < 5);
            read_addr = $urandom_range(0, 7); write_addr = $urandom_range(0, 7); write_data = $urandom;
            if (read_en && write_en && read_addr == write_addr) write_addr = write_addr ^ 8'd1 << $urandom_range(0, 2);
            if ($urandom_range(0, 300) == 0) begin read_en = 0; write_en = 0; mid_reset(); end
            @(negedge clk);
        end
        report();
        $finish;
    end

    task automatic report();
        if (errc[0]) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", errc[0], errt[0]);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");
        $display("Hint: Total mismatched samples is %0d out of %0d samples", errors, samples);
    endtask

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end

    initial begin
        #10000000;
        $display("TIMEOUT");
        $finish();
    end
endmodule
