module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire a,
    output reg  match
);
    reg [8:0] sr;
    reg front, back;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr <= 9'd0;
            front <= 1'b0;
            back <= 1'b0;
            match <= 1'b0;
        end else begin
            sr <= {sr[7:0], a};
            front <= (sr[8:6] == 3'b011);
            back  <= (sr[2:0] == 3'b110);
            match <= front & back;
        end
    end
endmodule
