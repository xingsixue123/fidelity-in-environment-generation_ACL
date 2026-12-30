module RefModule (
    input wire clk,
    input logic rst_n,
    input logic mode,
    output logic [3:0] number,
    output logic zero
);
    logic [3:0] count;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin
            count <= 0;
            number <= 0;
            zero <= 0;
        end else begin
            if (mode) count <= (count == 9) ? 0 : count + 1;
            else count <= (count == 0) ? 9 : count - 1;
            number <= count;
            zero <= (count == 0);
        end
    end
endmodule

