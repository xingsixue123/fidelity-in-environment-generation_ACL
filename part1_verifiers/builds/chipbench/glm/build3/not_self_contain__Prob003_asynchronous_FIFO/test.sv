`timescale 1 ps/1 ps

module stimulus_gen (
    input clk,
    output logic wrstn,
    output logic rrstn,
    output logic winc,
    output logic rinc,
    output logic [7:0] wdata
);
    initial begin
        winc = 1'b0;
        rinc = 1'b0;
        wdata = 8'b0;
        wrstn = 1'b0;
        rrstn = 1'b0;
        @(posedge clk);
        wrstn = 1'b1;
        rrstn = 1'b1;
        repeat (400) begin
            @(posedge clk);
            winc = $urandom_range(0, 1);
            rinc = $urandom_range(0, 1);
            wdata = $urandom_range(0, 255);
        end
        wrstn = 1'b0;
        rrstn = 1'b0;
        @(posedge clk);
        wrstn = 1'b1;
        rrstn = 1'b1;
        repeat (50) begin
            @(posedge clk);
            winc = $urandom_range(0, 1);
            rinc = $urandom_range(0, 1);
            wdata = $urandom_range(0, 255);
        end
        #1 $finish;
    end
endmodule

module tb;
    reg clk = 0;
    initial forever #5 clk = ~clk;

    logic wrstn;
    logic rrstn;

    reg wclk = 0;
    always #5 wclk = ~wclk;
    reg rclk = 0;
    always #50 rclk = ~rclk;
    logic winc;
    logic rinc;
    logic [7:0] wdata;
    logic wfull;
    logic rempty;
    logic [7:0] rdata;
    logic wfull_ref;
    logic rempty_ref;
    logic [7:0] rdata_ref;
    logic wfull_dut;
    logic rempty_dut;
    logic [7:0] rdata_dut;


    stimulus_gen stim1 (
        .clk,
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata)

    );

    RefModule good1 (
        .clk(clk),
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_ref),
        .rempty(rempty_ref),
        .rdata(rdata_ref)
    );

    TopModule top_module1 (
        .clk(clk),
        .wclk(wclk),
        .rclk(rclk),
        .wrstn(wrstn),
        .rrstn(rrstn),
        .winc(winc),
        .rinc(rinc),
        .wdata(wdata),
        .wfull(wfull_dut),
        .rempty(rempty_dut),
        .rdata(rdata_dut)
    );

    int stats1_errors = 0;
    int stats1_clocks = 0;

    always @(posedge clk or negedge clk) begin
        stats1_clocks++;
        if (!(wfull_ref === wfull_dut && rempty_ref === rempty_dut && rdata_ref === rdata_dut)) stats1_errors++;
    end

    final begin
        $display("Simulation finished at %0d ps", $time);
        $display("Mismatches: %0d in %0d samples", stats1_errors, stats1_clocks);
    end

    initial begin
        #1000000 begin $display("TIMEOUT"); $finish(); end
    end
endmodule
