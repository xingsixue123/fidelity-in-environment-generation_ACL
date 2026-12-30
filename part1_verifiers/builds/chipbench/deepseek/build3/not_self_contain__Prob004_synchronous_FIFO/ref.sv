module RefModule #(
    parameter WIDTH = 8,
    parameter DEPTH = 16
) (
    input  wire              clk,
    input  wire              rst_n,
    input  wire              winc,
    input  wire              rinc,
    input  wire [WIDTH-1:0]  wdata,
    output reg               wfull,
    output reg               rempty,
    output reg  [WIDTH-1:0]  rdata
);
    localparam AW = $clog2(DEPTH);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW:0] wbin, rbin;
    wire write_accept = winc && !wfull;
    wire read_accept  = rinc && !rempty;
    wire [AW:0] wbin_eff = wbin + write_accept;
    wire [AW:0] rbin_eff = rbin + read_accept;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wbin <= 0; rbin <= 0; wfull <= 1'b0; rempty <= 1'b1; rdata <= {WIDTH{1'b0}};
        end else begin
            wbin <= wbin_eff;
            rbin <= rbin_eff;
            wfull <= (wbin_eff[AW] != rbin_eff[AW]) && (wbin_eff[AW-1:0] == rbin_eff[AW-1:0]);
            rempty <= (wbin_eff == rbin_eff);
        end
    end

    always @(posedge clk) begin
        if (write_accept) mem[wbin[AW-1:0]] <= wdata;
        if (read_accept) rdata <= mem[rbin[AW-1:0]];
    end
endmodule
