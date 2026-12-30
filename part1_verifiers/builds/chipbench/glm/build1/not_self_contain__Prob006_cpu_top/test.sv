`timescale 1ns/1ns

module tb;
    timeunit 1ns;
    timeprecision 1ns;
    integer stats_errors = 0;
    integer stats_samples = 0;
    integer stats_errors_clk = 0;
    integer stats_first_time = 0;

    bit clk_rise = 0;
    bit clk_fall = 0;
    bit strobe = 0;
    int timeout_cycles = 100000;

    initial begin
        $dumpfile("wave.vcd");
        $dumpvars(0, tb);
    end

    task automatic wait_for_end_of_timestep;
        repeat (6) begin
            strobe <= !strobe;
            @(strobe);
        end
    endtask

    task automatic note_sample;
        input logic ok;
        begin
            stats_samples = stats_samples + 1;
            if (!ok) begin
                if (stats_errors == 0) stats_first_time = $time;
                stats_errors = stats_errors + 1;
            end
        end
    endtask

    task automatic note_clk_sample;
        input logic ok;
        begin
            stats_samples = stats_samples + 1;
            if (!ok) begin
                if (stats_errors == 0) stats_first_time = $time;
                stats_errors = stats_errors + 1;
            end
        end
    endtask

    task automatic finish_check;
        begin
            $display("Simulation finished at %0t", $time);
            $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
            $finish;
        end
    endtask

    initial begin
        #(timeout_cycles * 10);
        $display("TIMEOUT");
        $finish;
    end

    logic [15:0] PROGRAM [0:15];
    logic clk = 0, reset_n = 0, inputReady = 0;
    logic [15:0] data_bus_drv;
    wire [15:0] data_bus;
    assign #1 data_bus = data_bus_drv;
    logic readM_ref, readM_dut; logic [15:0] address_ref, address_dut, num_ref, num_dut, port_ref, port_dut;
    always #5 clk = ~clk;
    RefModule ref_i(.readM(readM_ref), .address(address_ref), .data(data_bus), .inputReady, .reset_n, .clk, .num_inst(num_ref), .output_port(port_ref));
    TopModule dut_i(.readM(readM_dut), .address(address_dut), .data(data_bus), .inputReady, .reset_n, .clk, .num_inst(num_dut), .output_port(port_dut));

    logic [15:0] memory [0:255];
    initial begin
        PROGRAM[0] = 16'hf100; PROGRAM[1] = 16'hf405; PROGRAM[2] = 16'hf283; PROGRAM[3] = 16'hf487;
        PROGRAM[4] = 16'hf802; PROGRAM[5] = 16'hf703; PROGRAM[6] = 16'hf104; PROGRAM[7] = 16'hf280;
        PROGRAM[8] = 16'hf10b; PROGRAM[9] = 16'hf405; PROGRAM[10] = 16'hf286; PROGRAM[11] = 16'hf380;
        PROGRAM[12] = 16'hf281; PROGRAM[13] = 16'hf043; PROGRAM[14] = 16'hf400; PROGRAM[15] = 16'hff9d;
        for (int i = 0; i < 256; i++) memory[i] = 16'hf3ff;
        for (int i = 0; i < 16; i++) memory[i] = PROGRAM[i];
        repeat (3) @(posedge clk); #1 reset_n = 1;
        repeat (1200) begin
            @(posedge clk);
            #2;
            inputReady = ($urandom_range(0,2) != 0);
            if (readM_dut) data_bus_drv = memory[address_dut];
            else if (address_dut < 256 && address_dut != 0) begin
                memory[address_dut] = data_bus;
                data_bus_drv = 'z;
            end else data_bus_drv = 'z;
            note_sample((readM_dut === readM_ref) && (address_dut === address_ref) && (num_dut === num_ref) && (port_dut === port_ref));
        end
        finish_check;
    end
endmodule
