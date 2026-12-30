module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic a,
    output logic match
);
    logic [8:0] shift; logic front_valid, back_valid;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) shift <= 0; else shift <= {shift[7:0], a};
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) front_valid <= 0; else front_valid <= (shift[8:6] == 3'b011);
    end
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) back_valid <= 0; else back_valid <= (shift[2:0] == 3'b110);
    end
    assign match = front_valid && back_valid;
endmodule
