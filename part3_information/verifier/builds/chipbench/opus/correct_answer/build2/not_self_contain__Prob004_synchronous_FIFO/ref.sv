// Reference synchronous FIFO: count-based full/empty, registered read data
// (behaves like the provided dual_port_RAM: rdata updates on the read edge).
module RefModule #(parameter WIDTH = 8, parameter DEPTH = 16) (
    input                  clk,
    input                  rst_n,
    input                  winc,
    input                  rinc,
    input      [WIDTH-1:0] wdata,
    output                 wfull,
    output                 rempty,
    output reg [WIDTH-1:0] rdata
);
    localparam AW = $clog2(DEPTH);
    reg [WIDTH-1:0] mem [0:DEPTH-1];
    reg [AW-1:0] wp, rp;
    reg [AW:0]   count;

    wire we = winc && !wfull;
    wire re = rinc && !rempty;

    assign wfull  = (count == DEPTH);
    assign rempty = (count == 0);

    always @(posedge clk) begin
        if (we) mem[wp] <= wdata;
        if (re) rdata   <= mem[rp];
    end

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            wp <= 0; rp <= 0; count <= 0;
        end else begin
            if (we) wp <= (wp == DEPTH-1) ? 0 : wp + 1'b1;
            if (re) rp <= (rp == DEPTH-1) ? 0 : rp + 1'b1;
            case ({we, re})
                2'b10: count <= count + 1'b1;
                2'b01: count <= count - 1'b1;
                default: ;
            endcase
        end
    end
endmodule
