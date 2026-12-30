`timescale 1ns/1ns
module tb;
    localparam integer MAX_SAMPLES = 100000;

    integer errors;
    integer samples;
    integer iteration;

    logic readM_ref, readM_dut;
    logic [16-1:0] address_ref, address_dut;
    wire [16-1:0] data_ref, data_dut;
    logic inputReady;
    reg reset_n;
    reg clk;
    logic [16-1:0] num_inst_ref, num_inst_dut;
    logic [16-1:0] output_port_ref, output_port_dut;
    initial begin clk = 1'b0; forever #5 clk = ~clk; end

    task drive_inputs;
        begin
            inputReady = $urandom & 1'b1;
        end
    endtask

    task take_sample;
        begin
            if (samples < MAX_SAMPLES) begin
                samples = samples + 1;
                if (({readM_ref, address_ref, data_ref, num_inst_ref, output_port_ref}) !== ({readM_dut, address_dut, data_dut, num_inst_dut, output_port_dut})) begin
                    errors = errors + 1;
                end
            end
        end
    endtask

    always @(posedge clk or negedge clk) take_sample;


    reg [15:0] Ref_memory [0:65535];
    reg [15:0] Dut_memory [0:65535];
    integer memory_index;
    initial begin
        for (memory_index = 0; memory_index < 65536; memory_index = memory_index + 1) begin
            Ref_memory[memory_index] = $urandom;
            Dut_memory[memory_index] = Ref_memory[memory_index];
        end
        Ref_memory[0] = 16'hf003;
        Ref_memory[1] = 16'h4103;
        Ref_memory[2] = 16'h65ff;
        Ref_memory[3] = 16'hf01c;
        Ref_memory[4] = 16'hf402;
        Ref_memory[5] = 16'hf700;
        Ref_memory[6] = 16'h8105;
        Ref_memory[7] = 16'h7005;
        Ref_memory[8] = 16'hf01c;
        Ref_memory[9] = 16'hf01c;
        Dut_memory[0] = Ref_memory[0];
        Dut_memory[1] = Ref_memory[1];
        Dut_memory[2] = Ref_memory[2];
        Dut_memory[3] = Ref_memory[3];
        Dut_memory[4] = Ref_memory[4];
        Dut_memory[5] = Ref_memory[5];
        Dut_memory[6] = Ref_memory[6];
        Dut_memory[7] = Ref_memory[7];
        Dut_memory[8] = Ref_memory[8];
        Dut_memory[9] = Ref_memory[9];
    end
    always @(posedge clk) begin
        if (reset_n && !readM_ref && inputReady) Ref_memory[address_ref] <= data_ref;
        if (reset_n && !readM_dut && inputReady) Dut_memory[address_dut] <= data_dut;
    end
    assign data_ref = readM_ref ? Ref_memory[address_ref] : 16'bz;
    assign data_dut = readM_dut ? Dut_memory[address_dut] : 16'bz;


    RefModule reference (
        .readM(readM_ref),
        .address(address_ref),
        .data(data_ref),
        .inputReady(inputReady),
        .reset_n(reset_n),
        .clk(clk),
        .num_inst(num_inst_ref),
        .output_port(output_port_ref)
    );

    TopModule candidate (
        .readM(readM_dut),
        .address(address_dut),
        .data(data_dut),
        .inputReady(inputReady),
        .reset_n(reset_n),
        .clk(clk),
        .num_inst(num_inst_dut),
        .output_port(output_port_dut)
    );

    initial begin
        errors = 0;
        samples = 0;
    iteration = 0;
        inputReady = 1'b0;
        reset_n = 1'b0;
        repeat (5) @(posedge clk);
        reset_n = 1'b1;
        repeat (10000) begin
            iteration = iteration + 1;
            if ((iteration % 97) == 0) begin
                reset_n = 1'b0;
            end else begin
                reset_n = 1'b1;
            end
            @(negedge clk);
            drive_inputs;
            #1;
            take_sample;
        end
        #10;
        $display("Mismatches: %0d in %0d samples", errors, samples);
        $finish;
    end

    initial begin
        #1000000;
        $display("TIMEOUT");
        $finish;
    end
endmodule

