`timescale 1ns/1ps

module tb;
    reg clk = 0;
    always #5 clk = ~clk;

    reg rst_n, winc, rinc;
    reg [7:0] wdata;
    wire wfull_ref16, rempty_ref16, wfull_dut16, rempty_dut16;
    wire wfull_ref4, rempty_ref4, wfull_dut4, rempty_dut4;
    wire wfull_ref32, rempty_ref32, wfull_dut32, rempty_dut32;
    wire [7:0] rdata_ref16, rdata_dut16;
    wire [7:0] rdata_ref4, rdata_dut4;
    wire [7:0] rdata_ref32, rdata_dut32;
    integer errors = 0, samples = 0, i;

    RefModule r16(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref16), .rempty(rempty_ref16), .rdata(rdata_ref16));
    TopModule d16(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut16), .rempty(rempty_dut16), .rdata(rdata_dut16));

    RefModule #(.WIDTH(8), .DEPTH(4)) r4(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref4), .rempty(rempty_ref4), .rdata(rdata_ref4));
    TopModule #(.WIDTH(8), .DEPTH(4)) d4(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut4), .rempty(rempty_dut4), .rdata(rdata_dut4));

    RefModule #(.WIDTH(8), .DEPTH(32)) r32(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_ref32), .rempty(rempty_ref32), .rdata(rdata_ref32));
    TopModule #(.WIDTH(8), .DEPTH(32)) d32(.clk(clk), .rst_n(rst_n), .winc(winc), .rinc(rinc), .wdata(wdata),
        .wfull(wfull_dut32), .rempty(rempty_dut32), .rdata(rdata_dut32));

    task automatic check;
        begin
            samples = samples + 1;
            if (wfull_ref16 !== wfull_dut16) errors = errors + 1;
            if (rempty_ref16 !== rempty_dut16) errors = errors + 1;
            if (!((^rdata_ref16) === 1'bx) && (rdata_ref16 !== rdata_dut16)) errors = errors + 1;
            if (wfull_ref4 !== wfull_dut4) errors = errors + 1;
            if (rempty_ref4 !== rempty_dut4) errors = errors + 1;
            if (!((^rdata_ref4) === 1'bx) && (rdata_ref4 !== rdata_dut4)) errors = errors + 1;
            if (wfull_ref32 !== wfull_dut32) errors = errors + 1;
            if (rempty_ref32 !== rempty_dut32) errors = errors + 1;
            if (!((^rdata_ref32) === 1'bx) && (rdata_ref32 !== rdata_dut32)) errors = errors + 1;
        end
    endtask

    always @(posedge clk) begin
        #1;
        check;
    end

    initial begin
        rst_n = 1'b0; winc = 1'b0; rinc = 1'b0; wdata = 8'd0;
        #1 check;
        repeat (2) @(posedge clk);
        @(negedge clk) rst_n = 1'b1;
        @(negedge clk) begin winc = 1'b1; wdata = 8'd1; end
        repeat (40) begin
            @(negedge clk);
            wdata = wdata + 8'd1;
        end
        @(negedge clk) winc = 1'b0;
        repeat (2) @(posedge clk);
        @(negedge clk) rinc = 1'b1;
        repeat (42) @(negedge clk);
        @(negedge clk) rinc = 1'b0;
        repeat (2) @(posedge clk);

        for (i = 0; i < 800; i = i + 1) begin
            @(negedge clk);
            winc = $urandom;
            rinc = $urandom;
            wdata = $urandom;
        end
        @(negedge clk) begin winc = 1'b0; rinc = 1'b0; end
        repeat (3) @(posedge clk);
        @(negedge clk) rst_n = 1'b0;
        #1 check;
        repeat (2) @(posedge clk);
        @(negedge clk) rst_n = 1'b1;
        repeat (50) @(posedge clk);
        @(negedge clk);
        $finish;
    end

    final begin
        $display("Mismatches: %0d in %0d samples", errors, samples);
    end
endmodule
