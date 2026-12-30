`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic [15:0] data_drive,
    output logic reset_n,
    output logic inputReady
);
    initial begin
        data_drive = 16'b0;
        inputReady = 1'b0;
        reset_n = 1'b0;
        @(posedge clk);
        reset_n = 1'b1;
        repeat (400) begin
            @(posedge clk);
            data_drive = $urandom();
            inputReady = $urandom_range(0, 1);
        end
        reset_n = 1'b0;
        @(posedge clk);
        reset_n = 1'b1;
        repeat (50) begin
            @(posedge clk);
            data_drive = $urandom();
            inputReady = $urandom_range(0, 1);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic reset_n;


    logic inputReady;
    logic readM;
    logic [15:0] address;
    logic [15:0] num_inst;
    logic [15:0] output_port;
    logic readM_ref;
    logic [15:0] address_ref;
    logic [15:0] num_inst_ref;
    logic [15:0] output_port_ref;
    logic readM_dut;
    logic [15:0] address_dut;
    logic [15:0] num_inst_dut;
    logic [15:0] output_port_dut;
    wire [15:0] data;
    assign data = data_drive;


    stimulus_gen stim1 (
        .clk,
        .reset_n(reset_n),
        .inputReady(inputReady)
,        .data_drive(data_drive)
    );

    RefModule good1 (
        .clk(clk),
        .reset_n(reset_n),
        .inputReady(inputReady),
        .readM(readM_ref),
        .address(address_ref),
        .num_inst(num_inst_ref),
        .output_port(output_port_ref),
        .data(data)
    );

    TopModule top_module1 (
        .clk(clk),
        .reset_n(reset_n),
        .inputReady(inputReady),
        .readM(readM_dut),
        .address(address_dut),
        .num_inst(num_inst_dut),
        .output_port(output_port_dut),
        .data(data)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(readM_ref === readM_dut && address_ref === address_dut && num_inst_ref === num_inst_dut && output_port_ref === output_port_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
