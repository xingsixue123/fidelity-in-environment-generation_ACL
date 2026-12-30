module RefModule(
    input  logic clk,
    input  logic rst_n,
    input  logic [9:0] money,
    input  logic set,
    input  logic boost,
    output logic [9:0] remain,
    output logic yellow,
    output logic red
);
    logic [9:0] current;
    logic yellow_next, red_next;
    always_ff @(posedge clk or negedge rst_n) begin
        if (!rst_n) begin remain <= 0; yellow <= 0; red <= 0; current <= 0; yellow_next <= 0; red_next <= 0; end
        else begin
            if (set) current <= current + money;
            else if (boost && current >= 2) current <= current - 2;
            else if (!boost && current >= 1) current <= current - 1;
            remain <= current;
            yellow_next <= (current > 0) && (current < 10);
            red_next <= boost ? (current < 2) : (current < 1);
            yellow <= yellow_next;
            red <= red_next;
        end
    end
endmodule
