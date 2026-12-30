module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire a,
    output reg  match
);
    reg [7:0] a_tem;
    localparam [7:0] PATTERN = 8'b0111_0001;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            a_tem <= 8'd0;
            match <= 1'b0;
        end else begin
            a_tem <= {a_tem[6:0], a};
            match <= (a_tem == PATTERN);
        end
    end
endmodule
