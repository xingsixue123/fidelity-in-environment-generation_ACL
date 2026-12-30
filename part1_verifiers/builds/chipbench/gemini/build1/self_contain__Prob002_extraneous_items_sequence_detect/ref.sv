module RefModule (
    input  logic clk,
    input  logic rst_n,
    input  logic a,
    output logic match
);
    logic [8:0] sr;
    logic       front_ok;
    logic       back_ok;

    always @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            sr       <= 9'b0;
            front_ok <= 1'b0;
            back_ok  <= 1'b0;
        end else begin
            sr       <= {sr[7:0], a};
            front_ok <= (sr[8:6] == 3'b011);
            back_ok  <= (sr[2:0] == 3'b110);
        end
    end

    assign match = front_ok && back_ok;
endmodule
