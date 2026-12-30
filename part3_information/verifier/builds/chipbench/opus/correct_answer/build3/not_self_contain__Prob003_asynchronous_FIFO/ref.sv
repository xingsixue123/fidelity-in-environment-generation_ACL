// Reference model: asynchronous FIFO (WIDTH=8, DEPTH=16 in the testbench).
//  - binary pointers advance on accepted writes/reads; full/empty are combinational compares of the
//    local Gray pointer with the synchronized remote Gray pointer;
//  - each Gray pointer is registered in its own domain (1 edge) and then passes a 2-flop synchronizer
//    in the other domain (2 edges): "one edge of its own clock plus two edges of the other clock";
//  - rdata behaves like the provided dual_port_RAM read port (registered on an accepted read, not reset).
module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input                  wclk,
    input                  rclk,
    input                  wrstn,
    input                  rrstn,
    input                  winc,
    input                  rinc,
    input      [WIDTH-1:0] wdata,
    output                 wfull,
    output                 rempty,
    output reg [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW:0] wbin, rbin, wgray_r, rgray_r, wq1, wq2, rq1, rq2;
    wire [AW:0] wgray = wbin ^ (wbin >> 1);
    wire [AW:0] rgray = rbin ^ (rbin >> 1);

    assign wfull  = (wgray == {~rq2[AW:AW-1], rq2[AW-2:0]});
    assign rempty = (rgray == wq2);

    always @(posedge wclk or negedge wrstn) begin
        if (!wrstn) begin
            wbin <= 0; wgray_r <= 0; rq1 <= 0; rq2 <= 0;
        end else begin
            if (winc && !wfull) begin
                mem[wbin[AW-1:0]] <= wdata;
                wbin <= wbin + 1'b1;
            end
            wgray_r <= wgray;
            rq1 <= rgray_r;
            rq2 <= rq1;
        end
    end

    always @(posedge rclk or negedge rrstn) begin
        if (!rrstn) begin
            rbin <= 0; rgray_r <= 0; wq1 <= 0; wq2 <= 0;
        end else begin
            if (rinc && !rempty) begin
                rdata <= mem[rbin[AW-1:0]];
                rbin  <= rbin + 1'b1;
            end
            rgray_r <= rgray;
            wq1 <= wgray_r;
            wq2 <= wq1;
        end
    end
endmodule
