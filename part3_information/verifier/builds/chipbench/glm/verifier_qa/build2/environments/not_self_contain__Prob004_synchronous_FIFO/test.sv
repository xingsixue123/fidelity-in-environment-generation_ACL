`timescale 1ps/1ps
module tb;
reg clk = 0;
always #5 clk = ~clk;
integer stats_errors = 0;
integer stats_samples = 0;
reg rst_n = 0;
reg winc = 0;
reg rinc = 0;
reg [7:0] wdata = 0;
wire wf16_ref, re16_ref, wf4_ref, re4_ref, wf32_ref, re32_ref;
wire [7:0] rd16_ref, rd4_ref, rd32_ref;
wire wf16_dut, re16_dut, wf4_dut, re4_dut, wf32_dut, re32_dut;
wire [7:0] rd16_dut, rd4_dut, rd32_dut;

RefModule ref16(.clk, .rst_n, .winc, .rinc, .wdata, .wfull(wf16_ref), .rempty(re16_ref), .rdata(rd16_ref));
RefModule ref4(.clk, .rst_n, .winc, .rinc, .wdata, .wfull(wf4_ref), .rempty(re4_ref), .rdata(rd4_ref));
RefModule ref32(.clk, .rst_n, .winc, .rinc, .wdata, .wfull(wf32_ref), .rempty(re32_ref), .rdata(rd32_ref));
TopModule dut16(.clk, .rst_n, .winc, .rinc, .wdata, .wfull(wf16_dut), .rempty(re16_dut), .rdata(rd16_dut));
TopModule dut4(.clk, .rst_n, .winc, .rinc, .wdata, .wfull(wf4_dut), .rempty(re4_dut), .rdata(rd4_dut));
TopModule dut32(.clk, .rst_n, .winc, .rinc, .wdata, .wfull(wf32_dut), .rempty(re32_dut), .rdata(rd32_dut));

task sample;
    begin
        stats_samples = stats_samples + 1;
        if (!(wf16_ref === 1'bx) && wf16_ref !== wf16_dut) stats_errors = stats_errors + 1;
        if (!(re16_ref === 1'bx) && re16_ref !== re16_dut) stats_errors = stats_errors + 1;
        if (!(rd16_ref === 8'bx) && rd16_ref !== rd16_dut) stats_errors = stats_errors + 1;
        if (!(wf4_ref === 1'bx) && wf4_ref !== wf4_dut) stats_errors = stats_errors + 1;
        if (!(re4_ref === 1'bx) && re4_ref !== re4_dut) stats_errors = stats_errors + 1;
        if (!(rd4_ref === 8'bx) && rd4_ref !== rd4_dut) stats_errors = stats_errors + 1;
        if (!(wf32_ref === 1'bx) && wf32_ref !== wf32_dut) stats_errors = stats_errors + 1;
        if (!(re32_ref === 1'bx) && re32_ref !== re32_dut) stats_errors = stats_errors + 1;
        if (!(rd32_ref === 8'bx) && rd32_ref !== rd32_dut) stats_errors = stats_errors + 1;
    end
endtask

always @(posedge clk) begin #3 sample; end
always @(negedge clk) begin #3 sample; end

initial begin
    rst_n = 0; winc = 0; rinc = 0; wdata = 0;
    repeat (4) @(posedge clk);
    #2 rst_n = 1;
    repeat (1200) begin
        #10 begin
            winc = $urandom;
            rinc = $urandom;
            wdata = $urandom;
        end
    end
    $finish;
end

initial begin
    #2000000;
    $display("TIMEOUT");
    $finish;
end
final $display("Mismatches: %0d in %0d samples", stats_errors, stats_samples);
endmodule
