module RefModule (
    input  wire clk,
    input  wire rst_n,
    input  wire a,
    output wire match
);

    reg [8:0] shift_reg;
    reg       front_match;
    reg       back_match;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            shift_reg   <= 9'b0;
            front_match <= 1'b0;
            back_match  <= 1'b0;
        end else begin
            shift_reg   <= {shift_reg[7:0], a};
            front_match <= (shift_reg[8:6] == 3'b011);
            back_match  <= (shift_reg[2:0] == 3'b110);
        end
    end

    assign match = front_match & back_match;

endmodule
