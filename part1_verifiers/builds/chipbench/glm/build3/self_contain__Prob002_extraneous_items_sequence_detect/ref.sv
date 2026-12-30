module RefModule (
    input wire clk,
    input logic rst_n,
    input logic a,
    output logic match
);
    logic [8:0] shift;
    logic front, back;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) shift <= 9'b0;
        else shift <= {shift[7:0], a};
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) front <= 0;
        else front <= (shift[8:6] == 3'b011);
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) back <= 0;
        else back <= (shift[2:0] == 3'b110);
    end
    assign match = front && back;
endmodule

