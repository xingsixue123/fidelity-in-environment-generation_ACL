`timescale 1 ps/1 ps

module stimulus_gen (
    input  clk,
    output logic       rst_n,
    output logic       read_en,
    output logic       write_en,
    output logic [7:0] read_addr,
    output logic [7:0] write_addr,
    output logic [3:0] write_data
);
    // Reset pulse: write_en is held low around the pulse and at its release.
    task tb_reset_pulse;
        @(posedge clk) write_en <= 1'b0;
        #2 rst_n <= 1'b0;                 // asserted between clock edges
        @(posedge clk) begin read_en <= 1'b1; read_addr <= $urandom % 8; end
        #3 rst_n <= 1'b1;                 // released between clock edges
    endtask

    initial begin
        // Reset at time 0; a read and a write are requested during reset (must be ignored).
        // write_en is dropped before the release.
        rst_n <= 1'b0; read_en <= 1'b1; write_en <= 1'b1;
        read_addr <= 8'd3; write_addr <= 8'd3; write_data <= 4'hA;
        repeat (2) @(posedge clk);
        write_en <= 1'b0;
        @(negedge clk) rst_n <= 1'b1;

        // Read all locations after reset: all zero
        for (int i = 0; i < 8; i++) @(posedge clk) begin read_en <= 1'b1; read_addr <= i; end
        // Write all locations (no read: read_data must hold)
        for (int i = 0; i < 8; i++) @(posedge clk) begin
            read_en <= 1'b0; read_addr <= 7 - i;
            write_en <= 1'b1; write_addr <= i; write_data <= 4'(i * 5 + 3);
        end
        @(posedge clk) write_en <= 1'b0;
        // Read back, alternating with read_en=0 cycles (hold)
        for (int i = 0; i < 8; i++) begin
            @(posedge clk) begin read_en <= 1'b1; read_addr <= i; end
            @(posedge clk) begin read_en <= 1'b0; read_addr <= 7 - i; end
        end
        // write_en=0 with data on the bus must not write
        for (int i = 0; i < 8; i++) @(posedge clk) begin
            write_en <= 1'b0; write_addr <= i; write_data <= 4'hF;
            read_en <= 1'b1; read_addr <= i;
        end
        // Simultaneous read and write of the SAME address: read returns old contents
        for (int i = 0; i < 8; i++) begin
            @(posedge clk) begin
                write_en <= 1'b1; write_addr <= i; write_data <= ~4'(i * 5 + 3);
                read_en <= 1'b1; read_addr <= i;
            end
            @(posedge clk) begin write_en <= 1'b0; read_en <= 1'b1; read_addr <= i; end
        end
        // Simultaneous read and write of different addresses; write then read next cycle
        for (int i = 0; i < 8; i++) begin
            @(posedge clk) begin
                write_en <= 1'b1; write_addr <= i; write_data <= $urandom;
                read_en <= 1'b1; read_addr <= (i + 1) % 8;
            end
        end
        for (int i = 0; i < 8; i++) begin
            @(posedge clk) begin write_en <= 1'b1; write_addr <= i; write_data <= $urandom; read_en <= 1'b0; end
            @(posedge clk) begin write_en <= 1'b0; read_en <= 1'b1; read_addr <= i; end
        end
        // Reads of addresses beyond the 8 entries (unspecified -> don't care), writes
        // with out-of-range addresses only while write_en=0
        for (int i = 0; i < 4; i++) begin
            @(posedge clk) begin read_en <= 1'b1; read_addr <= 8 + $urandom % 248; write_en <= 1'b0; write_addr <= 8 + $urandom % 248; end
            @(posedge clk) begin read_en <= 1'b0; end
            @(posedge clk) begin read_en <= 1'b1; read_addr <= $urandom % 8; end
        end

        // Mid-test asynchronous reset with non-zero contents, then read everything back
        @(posedge clk) begin read_en <= 1'b1; read_addr <= 8'd5; end
        tb_reset_pulse();
        for (int i = 0; i < 8; i++) @(posedge clk) begin read_en <= 1'b1; read_addr <= i; write_en <= 1'b0; end

        // Random section
        repeat (2500) begin
            if ($urandom % 200 == 0) tb_reset_pulse();
            @(posedge clk) begin
                write_en   <= ($urandom % 2);
                write_data <= $urandom;
                read_en    <= ($urandom % 10) < 6;
                read_addr  <= ($urandom % 30 == 0) ? 8 + $urandom % 248 : $urandom % 8;
                write_addr <= $urandom % 8;
            end
            // occasional out-of-range write address while write is disabled
            if ($urandom % 30 == 0) begin
                @(posedge clk) begin write_en <= 1'b0; write_addr <= 8 + $urandom % 248; read_en <= 1'b0; end
            end
        end
        @(posedge clk) write_en <= 1'b0;
        for (int i = 0; i < 8; i++) @(posedge clk) begin read_en <= 1'b1; read_addr <= i; end

        @(posedge clk);
        #1 $finish;
    end
endmodule

module tb();
    typedef struct packed {
        int errors;
        int errortime;
        int errors_read_data;
        int errortime_read_data;
        int clocks;
    } stats;
    stats stats1;

    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic       rst_n;
    logic       read_en, write_en;
    logic [7:0] read_addr, write_addr;
    logic [3:0] write_data;
    logic [3:0] read_data_ref, read_data_dut;

    stimulus_gen stim1 (.clk, .rst_n, .read_en, .write_en, .read_addr, .write_addr, .write_data);
    RefModule good1 (.clk, .rst_n, .read_en, .write_en, .read_addr, .write_addr, .write_data,
                     .read_data(read_data_ref));
    TopModule top_module1 (.clk, .rst_n, .read_en, .write_en, .read_addr, .write_addr, .write_data,
                           .read_data(read_data_dut));

    // X/Z in the reference output means "don't care"; X/Z in the DUT output
    // where the reference is known is a mismatch.
    wire tb_match = ( { read_data_ref } === ( { read_data_ref } ^ { read_data_dut } ^ { read_data_ref } ) );

    // Sample 1 time unit before every clock edge (all signals settled).
    always begin
        #4;
        stats1.clocks++;
        if (!tb_match) begin
            if (stats1.errors == 0) stats1.errortime = $time;
            stats1.errors++;
        end
        if (read_data_ref !== (read_data_ref ^ read_data_dut ^ read_data_ref)) begin
            if (stats1.errors_read_data == 0) stats1.errortime_read_data = $time;
            stats1.errors_read_data++;
        end
        #1;
    end

    final begin
        if (stats1.errors_read_data) $display("Hint: Output '%s' has %0d mismatches. First mismatch occurred at time %0d.", "read_data", stats1.errors_read_data, stats1.errortime_read_data);
        else $display("Hint: Output '%s' has no mismatches.", "read_data");
        $display("Hint: Total mismatched samples is %1d out of %1d samples\n", stats1.errors, stats1.clocks);
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %1d in %1d samples", stats1.errors, stats1.clocks);
    end

    initial begin
        #1000000
        $display("TIMEOUT");
        $finish();
    end
endmodule
